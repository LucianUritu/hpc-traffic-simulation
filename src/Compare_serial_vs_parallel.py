"""
Serial vs Parallel Simulation Comparator - Compares tripinfo.xml and edgedata.xml between a serial simulation and a parallel (MPI)
simulation to calculate relative error.

Relative error is only calculated when the serial value is meaningful (> 0.01). When serial value is near-zero, only absolute error
is reported and the relative error is marked as "N/A" to avoid division-by-zero. 

HOW TO RUN: python compare_serial_parallel.py --serial-trip additional_tools/maastricht_4/tripinfo.xml --serial-edge additional_tools/maastricht_4/edgedata.xml --parallel-dir additional_tools/maastricht_4 --n-partitions 8
"""

import os
import argparse
import csv
import xml.etree.ElementTree as ET
from collections import defaultdict

ZERO_THRESHOLD = 0.01

TRIP_FIELDS = ["duration", "waitingTime", "timeLoss", "routeLength"]
EDGE_FIELDS = ["speed", "density", "occupancy", "waitingTime", "timeLoss"]


def parse_tripinfo(filepath):
    trips = {}
    try:
        tree = ET.parse(filepath)
    except ET.ParseError as e:
        print(f"  [WARN] Could not parse {filepath}: {e}")
        return trips
    for trip in tree.getroot().findall("tripinfo"):
        tid = trip.get("id")
        if tid is None:
            continue
        trips[tid] = {f: float(trip.get(f, 0) or 0) for f in TRIP_FIELDS}
    return trips


def parse_edgedata(filepath):
    edges = {}
    try:
        tree = ET.parse(filepath)
    except ET.ParseError as e:
        print(f"  [WARN] Could not parse {filepath}: {e}")
        return edges
    for interval in tree.getroot().findall(".//interval"):
        for edge in interval.findall("edge"):
            eid = edge.get("id")
            if eid is None:
                continue
            edges[eid] = {f: float(edge.get(f, 0) or 0) for f in EDGE_FIELDS}
    return edges


def merge_tripinfo_partitions(parallel_dir, n_partitions):
    merged = {}
    found = 0
    for i in range(n_partitions):
        path = os.path.join(parallel_dir, f"tripinfo_{i}.xml")
        if not os.path.exists(path):
            print(f"  [WARN] Missing: {path}")
            continue
        found += 1
        for tid, fields in parse_tripinfo(path).items():
            if tid in merged:
                for f in TRIP_FIELDS:
                    merged[tid][f] = (merged[tid][f] + fields[f]) / 2
            else:
                merged[tid] = fields
    print(f"  Loaded {found}/{n_partitions} tripinfo partitions → {len(merged)} trips")
    return merged


def merge_edgedata_partitions(parallel_dir, n_partitions):
    merged = {}
    counts = defaultdict(int)
    found = 0
    for i in range(n_partitions):
        path = os.path.join(parallel_dir, f"edgedata_{i}.xml")
        if not os.path.exists(path):
            print(f"  [WARN] Missing: {path}")
            continue
        found += 1
        for eid, fields in parse_edgedata(path).items():
            if eid not in merged:
                merged[eid] = {f: 0.0 for f in EDGE_FIELDS}
            for f in EDGE_FIELDS:
                merged[eid][f] += fields[f]
            counts[eid] += 1
    for eid in merged:
        n = counts[eid]
        if n > 1:
            for f in EDGE_FIELDS:
                merged[eid][f] /= n
    print(f"  Loaded {found}/{n_partitions} edgedata partitions → {len(merged)} edges")
    return merged


# Error calculation
def calc_errors(serial_val, parallel_val):
    """
    Returns (abs_error, rel_error_or_None).
    rel_error is None when serial_val is near-zero (meaningless to divide).
    """
    abs_err = abs(parallel_val - serial_val)
    if abs(serial_val) < ZERO_THRESHOLD:
        return abs_err, None        
    return abs_err, abs_err / abs(serial_val)


def compare_trips(serial, parallel):
    common        = set(serial.keys()) & set(parallel.keys())
    only_parallel = len(parallel) - len(common)

    print(f"\n  Trips in serial:   {len(serial)}")
    print(f"  Trips in parallel: {len(parallel)}")
    print(f"  Common trips:      {len(common)}")
    if only_parallel:
        print(f"  [INFO] {only_parallel} trips only in parallel (different routes per partition)")

    rows = []
    for tid in sorted(common, key=lambda x: (len(x), x)):
        row = {"trip_id": tid}
        for f in TRIP_FIELDS:
            s = serial[tid][f]
            p = parallel[tid][f]
            abs_err, rel_err = calc_errors(s, p)
            row[f"serial_{f}"]    = round(s, 4)
            row[f"parallel_{f}"]  = round(p, 4)
            row[f"abs_error_{f}"] = round(abs_err, 6)
            row[f"rel_error_{f}"] = round(rel_err, 6) if rel_err is not None else "N/A"
        rows.append(row)
    return rows


def compare_edges(serial, parallel):
    common = set(serial.keys()) & set(parallel.keys())
    print(f"\n  Edges in serial:   {len(serial)}")
    print(f"  Edges in parallel: {len(parallel)}")
    print(f"  Common edges:      {len(common)}")

    rows = []
    for eid in sorted(common):
        row = {"edge_id": eid}
        for f in EDGE_FIELDS:
            s = serial[eid][f]
            p = parallel[eid][f]
            abs_err, rel_err = calc_errors(s, p)
            row[f"serial_{f}"]    = round(s, 4)
            row[f"parallel_{f}"]  = round(p, 4)
            row[f"abs_error_{f}"] = round(abs_err, 6)
            row[f"rel_error_{f}"] = round(rel_err, 6) if rel_err is not None else "N/A"
        rows.append(row)
    return rows


def print_summary(label, rows, fields):
    print(f"\n{'─'*60}")
    print(f"  {label} — Error Summary")
    print(f"{'─'*60}")
    print(f"  {'Field':<20}  {'Mean rel%':>10}  {'Max rel%':>10}  {'Mean abs':>10}  {'>5% count'}")
    print(f"  {'─'*55}")
    for f in fields:
        rel_key = f"rel_error_{f}"
        abs_key = f"abs_error_{f}"

        rel_errors = [r[rel_key] for r in rows if r.get(rel_key) != "N/A" and rel_key in r]
        abs_errors = [r[abs_key] for r in rows if abs_key in r]

        mean_rel = (sum(rel_errors) / len(rel_errors)) * 100 if rel_errors else float("nan")
        max_rel  = max(rel_errors) * 100 if rel_errors else float("nan")
        mean_abs = sum(abs_errors) / len(abs_errors) if abs_errors else float("nan")
        over5    = sum(1 for e in rel_errors if e > 0.05)
        skipped  = len(rows) - len(rel_errors)

        skip_note = f"  ({skipped} skipped — serial=0)" if skipped else ""
        print(f"  {f:<20}  {mean_rel:>9.2f}%  {max_rel:>9.2f}%  {mean_abs:>10.4f}  {over5}/{len(rel_errors)}{skip_note}")
    print(f"{'─'*60}")


def write_csv(rows, filepath):
    if not rows:
        print(f"  [WARN] No data to write to {filepath}")
        return
    with open(filepath, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"  Saved → {filepath}")


def parse_args():
    p = argparse.ArgumentParser(description="Compare serial vs parallel SUMO simulation results")
    p.add_argument("--serial-trip",  required=True)
    p.add_argument("--serial-edge",  required=True)
    p.add_argument("--parallel-dir", required=True)
    p.add_argument("--n-partitions", type=int, required=True)
    p.add_argument("--out-trip",     default="comparison_tripinfo.csv")
    p.add_argument("--out-edge",     default="comparison_edgedata.csv")
    return p.parse_args()


def main():
    args = parse_args()

    print("\n" + "=" * 60)
    print("  Serial vs Parallel Simulation Comparator")
    print("=" * 60)

    print(f"\n[1/4] Loading serial tripinfo:  {args.serial_trip}")
    serial_trips = parse_tripinfo(args.serial_trip)
    print(f"       → {len(serial_trips)} trips")

    print(f"\n[2/4] Loading serial edgedata:  {args.serial_edge}")
    serial_edges = parse_edgedata(args.serial_edge)
    print(f"       → {len(serial_edges)} edges")

    print(f"\n[3/4] Merging {args.n_partitions} parallel tripinfo partitions from: {args.parallel_dir}")
    parallel_trips = merge_tripinfo_partitions(args.parallel_dir, args.n_partitions)

    print(f"\n[4/4] Merging {args.n_partitions} parallel edgedata partitions")
    parallel_edges = merge_edgedata_partitions(args.parallel_dir, args.n_partitions)

    print("\n[Comparing trips...]")
    trip_rows = compare_trips(serial_trips, parallel_trips)

    print("\n[Comparing edges...]")
    edge_rows = compare_edges(serial_edges, parallel_edges)

    print_summary("TRIPINFO", trip_rows, TRIP_FIELDS)
    print_summary("EDGEDATA", edge_rows, EDGE_FIELDS)

    print("\n[Saving results...]")
    write_csv(trip_rows, args.out_trip)
    write_csv(edge_rows, args.out_edge)

    print("\n" + "=" * 60)
    print("  Done.")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()