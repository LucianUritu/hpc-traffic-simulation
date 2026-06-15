"""
filterGTFS.py — Filter a GTFS zip to a bounding box derived from a SUMO net.xml file.
"""

import csv, io, zipfile, xml.etree.ElementTree as ET

NET = "maastricht_pt_net.xml"
GTFS = "gtfs-nl.zip"
OUT = "filtered_gtfs.zip"
CHUNK = 100_000

# Bounding box from net.xml
parts = ET.parse(NET).getroot().find("location").get("origBoundary").split(",")
min_lon, min_lat, max_lon, max_lat = map(float, parts)
print(f"BBox: lon [{min_lon:.5f},{max_lon:.5f}] lat [{min_lat:.5f},{max_lat:.5f}]")

def read(zf, name):
    with zf.open(name) as f:
        return list(csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")))

def write(zf, name, rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()), lineterminator="\r\n")
    w.writeheader(); w.writerows(rows)
    zf.writestr(name, buf.getvalue().encode("utf-8"))
    print(f"  wrote {name} ({len(rows)} rows)")

with zipfile.ZipFile(GTFS, "r") as src, zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as dst:

    # 1. stops
    stops = [s for s in read(src, "stops.txt")
             if min_lon <= float(s["stop_lon"]) <= max_lon
             and min_lat <= float(s["stop_lat"]) <= max_lat]
    valid_stops = {s["stop_id"] for s in stops}
    print(f"stops: {len(stops)} kept")

    # 2. stop_times — chunked
    print("Filtering stop_times.txt in chunks...")
    filtered_st, valid_trips = [], set()
    with src.open("stop_times.txt") as f:
        reader = csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig"))
        chunk = []
        for row in reader:
            chunk.append(row)
            if len(chunk) >= CHUNK:
                hits = [r for r in chunk if r["stop_id"] in valid_stops]
                filtered_st.extend(hits)
                valid_trips.update(r["trip_id"] for r in hits)
                chunk = []
        hits = [r for r in chunk if r["stop_id"] in valid_stops]
        filtered_st.extend(hits)
        valid_trips.update(r["trip_id"] for r in hits)
    print(f"stop_times: {len(filtered_st)} kept, {len(valid_trips)} trips")

    # 3. trips
    trips = [t for t in read(src, "trips.txt") if t["trip_id"] in valid_trips]
    valid_routes = {t["route_id"] for t in trips}
    valid_services = {t["service_id"] for t in trips}
    valid_shapes = {t["shape_id"] for t in trips if t.get("shape_id","").strip()}
    print(f"trips: {len(trips)} kept")

    # 4. shapes
    shapes = [s for s in read(src, "shapes.txt") if s["shape_id"] in valid_shapes]
    print(f"shapes: {len(shapes)} kept")

    # 5. routes
    routes = [r for r in read(src, "routes.txt") if r["route_id"] in valid_routes]
    print(f"routes: {len(routes)} kept")

    # 6. calendar_dates
    cal_dates = [r for r in read(src, "calendar_dates.txt") if r["service_id"] in valid_services]
    print(f"calendar_dates: {len(cal_dates)} kept")

    # Write filtered files
    for name, rows in [("stops.txt", stops), ("stop_times.txt", filtered_st),
                       ("trips.txt", trips), ("shapes.txt", shapes),
                       ("routes.txt", routes), ("calendar_dates.txt", cal_dates)]:
        write(dst, name, rows)

    # Copy verbatim
    for name in ["agency.txt", "feed_info.txt", "transfers.txt"]:
        dst.writestr(name, src.read(name))
        print(f"  copied {name}")

print(f"\nDone -> {OUT}")
