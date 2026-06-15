"""
Written by Lars and Ivars to answer research question 2: how does bus frequency
affect bottleneck congestion?

Cars are removed before the simulation runs, so more buses means fewer cars
loaded. This models people switching from cars to buses. Buses are generated up
front; for each extra bus departure a fixed number of car trips is removed (the
cars-per-bus ratio).
"""

import csv
import os
import random
import subprocess
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor, as_completed

from generate_bus_routes import generate as generate_bus_routes
from bottleneckDetection import parse_osm_file, get_congestion

# Configuration

SUMO = "sumo"
OUTPUT_DIR = "group-3-hpc-1/busestestRQ2"
NET_FILE = "sumo/osm.net.xml" # to be changed
CAR_ROUTES = "sumo/osm.passenger.rou.xml"  # to be changed
CORES = 4
BEGIN = 0
END = 3600
BASE_PERIOD = 900
CARSPERBUS = 4    # car trips removed per extra bus departure

HEADWAYS = [900, 540, 420, 300, 240, 180, 120, 90, 60]

RQ1_BOTTLENECK_EDGES = [
    "-7127031#0",
    "-7127031#1",
    "7127031",
    "47307823#1",
    "7127031#0",
]


# Helpers
def headway_label(h):
    return f"{h // 60}min" if h % 60 == 0 else f"{h}s"


def safe_key(eid):
    return eid.replace("-", "_").replace("#", "_")


def make_bus_routes_for_headway(master_path, headway_s, out_path):
    tree = ET.parse(master_path)
    root = tree.getroot()
    for flow in root.iter("flow"):
        flow.set("period", str(headway_s))
    ET.indent(root, space="    ")
    ET.ElementTree(root).write(out_path, encoding="unicode", xml_declaration=True)


def make_scaled_car_routes(car_routes_path, out_path, cars_to_remove):
    # change demand file depending on cars to be removed at random
    tree = ET.parse(car_routes_path)
    root = tree.getroot()

    vehicles = root.findall("vehicle") + root.findall("flow")
    n_remove = min(cars_to_remove, len(vehicles))

    if n_remove > 0:
        for el in random.sample(vehicles, n_remove):
            root.remove(el)

    ET.indent(root, space="    ")
    ET.ElementTree(root).write(out_path, encoding="unicode", xml_declaration=True)
    return n_remove


def count_car_trips(car_routes_path):
    root = ET.parse(car_routes_path).getroot()
    return len(root.findall("vehicle")) + len(root.findall("flow"))


def extra_bus_departures(headway_s, n_bus_lines, sim_duration=END - BEGIN):
    base = sim_duration / BASE_PERIOD
    new = sim_duration / headway_s
    return max(0, round((new - base) * n_bus_lines))


# Results
def extract_edge_stats(edgedata_path):
    result = {"mean_speed_all": None, "mean_congestion_all": None}
    for eid in RQ1_BOTTLENECK_EDGES:
        s = safe_key(eid)
        result[f"congestion_{s}"] = None
        result[f"speed_{s}"] = None
    if not os.path.exists(edgedata_path):
        return result
    df = parse_osm_file(edgedata_path)
    if df is None or df.empty:
        return result
    df = df[df["sampledSeconds"] > 0]
    df = get_congestion(df)
    result["mean_speed_all"] = round(float(df["speed"].mean()), 4)
    result["mean_congestion_all"] = round(float(df["congestion_score"].mean()), 4)
    for eid in RQ1_BOTTLENECK_EDGES:
        row = df[df["edge_id"] == eid]
        s = safe_key(eid)
        if not row.empty:
            result[f"congestion_{s}"] = round(float(row["congestion_score"].iloc[0]), 4)
            result[f"speed_{s}"] = round(float(row["speed"].iloc[0]), 4)
    return result


def extract_tripinfo_stats(tripinfo_path):
    result = {"mean_duration": None, "mean_timeLoss": None}
    if not os.path.exists(tripinfo_path):
        return result
    root = ET.parse(tripinfo_path).getroot()
    durs, losses = [], []
    for trip in root.iter("tripinfo"):
        d = trip.get("duration")
        l = trip.get("timeLoss")
        if d:
            durs.append(float(d))
        if l:
            losses.append(float(l))
    if durs:
        result["mean_duration"] = round(sum(durs) / len(durs), 2)
    if losses:
        result["mean_timeLoss"] = round(sum(losses) / len(losses), 2)
    return result


def write_bottleneck_csv(run_dir, headway_s, edge_stats):
    path = os.path.join(run_dir, "bottleneck_stats.csv")
    rows = [{
        "headway_s": headway_s,
        "headway_label": headway_label(headway_s),
        "edge_id": eid,
        "speed": edge_stats.get(f"speed_{safe_key(eid)}"),
        "congestion_score": edge_stats.get(f"congestion_{safe_key(eid)}"),
    } for eid in RQ1_BOTTLENECK_EDGES]
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


# Per-scenario worker
def run_scenario(headway_s, net_file, original_car_routes, master_bus_routes, n_bus_lines):
    run_dir = os.path.join(OUTPUT_DIR, f"headway_{headway_s:04d}s")
    os.makedirs(run_dir, exist_ok=True)

    edgedata_path = os.path.join(run_dir, "edgedata.xml")
    tripinfo_path = os.path.join(run_dir, "tripinfo.xml")
    log_path = os.path.join(run_dir, "sumo.log")
    bus_routes = os.path.join(run_dir, "bus_routes.rou.xml")
    scaled_cars = os.path.join(run_dir, "car_routes_scaled.rou.xml")

    make_bus_routes_for_headway(master_bus_routes, headway_s, bus_routes)

    extra_buses = extra_bus_departures(headway_s, n_bus_lines)
    cars_to_remove = extra_buses * CARSPERBUS
    actual_removed = make_scaled_car_routes(original_car_routes, scaled_cars, cars_to_remove)

    cmd = [
        SUMO,
        "--net-file", net_file,
        "--route-files", f"{scaled_cars},{bus_routes}",
        "--edgedata-output", edgedata_path,
        "--tripinfo-output", tripinfo_path,
        "--begin", str(BEGIN),
        "--end", str(END),
        "--no-warnings", "true",
        "--no-step-log", "true",
        "--ignore-route-errors", "true",
    ]

    t0 = time.perf_counter()
    with open(log_path, "w") as logf:
        result = subprocess.run(cmd, stdout=logf, stderr=logf)
    elapsed = time.perf_counter() - t0

    status = "ok" if result.returncode == 0 else f"error({result.returncode})"
    edge_stats = extract_edge_stats(edgedata_path)
    trip_stats = extract_tripinfo_stats(tripinfo_path)
    write_bottleneck_csv(run_dir, headway_s, edge_stats)

    print(
        f"headway={headway_s:4d}s ({headway_label(headway_s):>5s}) | "
        f"extra_buses={extra_buses} | cars_removed={actual_removed} | "
        f"{status} | {elapsed:.1f}s"
    )

    row = {
        "headway_s": headway_s,
        "headway_label": headway_label(headway_s),
        "buses_per_hour": round(3600 / headway_s, 2),
        "extra_bus_departures": extra_buses,
        "cars_removed": actual_removed,
        "status": status,
        "elapsed_s": round(elapsed, 2),
        "mean_speed_all": edge_stats["mean_speed_all"],
        "mean_congestion_all": edge_stats["mean_congestion_all"],
        "mean_duration": trip_stats["mean_duration"],
        "mean_timeLoss": trip_stats["mean_timeLoss"],
    }
    for eid in RQ1_BOTTLENECK_EDGES:
        s = safe_key(eid)
        row[f"congestion_{s}"] = edge_stats[f"congestion_{s}"]
        row[f"speed_{s}"] = edge_stats[f"speed_{s}"]
    return row


# Batch runner
def run_sweep(headways, n_cores, net_file, car_routes):
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    master_bus_routes = os.path.join(OUTPUT_DIR, "master_bus_routes.rou.xml")
    generate_bus_routes(
        net_file=net_file, output_file=master_bus_routes,
        sim_begin=BEGIN, sim_end=END,
        bus_period=BASE_PERIOD, bus_type="bus", dry_run=False,
    )

    try:
        root = ET.parse(master_bus_routes).getroot()
        n_bus_lines = len(root.findall("flow"))
    except ET.ParseError:
        n_bus_lines = 1

    total_cars = count_car_trips(car_routes)
    print(f"{n_bus_lines} bus lines {total_cars} car trips in demand file")
    print(f"Removal ratio {CARSPERBUS}")
    print(f"Starting sweep: {len(headways)} scenarios on {n_cores} cores\n")

    rows = []
    t0 = time.perf_counter()

    with ProcessPoolExecutor(max_workers=n_cores) as ex:
        futures = {
            ex.submit(run_scenario, h, net_file, car_routes, master_bus_routes, n_bus_lines): h
            for h in headways
        }
        for fut in as_completed(futures):
            rows.append(fut.result())

    total = time.perf_counter() - t0
    rows.sort(key=lambda r: r["headway_s"])

    summary_path = os.path.join(OUTPUT_DIR, "frequency_sweep_summary.csv")
    if rows:
        with open(summary_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    bn_path = os.path.join(OUTPUT_DIR, "bottleneck_summary.csv")
    bn_fields = ["headway_s", "headway_label", "buses_per_hour",
                 "extra_bus_departures", "cars_removed",
                 "mean_speed_all", "mean_congestion_all",
                 "mean_duration", "mean_timeLoss"]
    for eid in RQ1_BOTTLENECK_EDGES:
        s = safe_key(eid)
        bn_fields += [f"speed_{s}", f"congestion_{s}"]
    with open(bn_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=bn_fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nSweep complete. Total: {total:.1f}s")
    print(f"Full summary       -> {summary_path}")
    print(f"Bottleneck summary -> {bn_path}")


if __name__ == "__main__":
    run_sweep(HEADWAYS, CORES, NET_FILE, CAR_ROUTES)
