"""
written by ivars. used to scale demand files made up of trip elements

scale_trips.py — Scale PT frequency in a SUMO gtfs2pt.py output file.

The gtfs2pt.py tool produces a <routes> file containing:
  - <route id="TRIP_ID" edges="..."> with nested <stop> elements (one per distinct GTFS trip)
  - <vehicle id="TRIP_ID.DAY" route="TRIP_ID" type="..." depart="SECONDS" line="LINE_NR">
    with optional nested <param> elements

Each <vehicle> references exactly one <route> via the 'route' attribute.

Scaling strategy:
  - Vehicles are grouped by the 'route' attribute.
  - For scale > 1: extra vehicles are created by duplicating existing ones, each
    referencing the same underlying route pattern. Departure times are
    redistributed evenly across each route's time window.
  - For scale < 1: vehicles are pruned to keep an evenly-spaced subset.
  - <route> elements are NEVER duplicated — vehicles always reference existing routes.

Departure times are in SECONDS (plain float), as produced by gtfs2pt.py.

Usage:
    python scale_trips.py -i gtfsPublicTransportFileName.xml -o outputFileName.rou.xml -s 1.5
"""

import argparse
import copy
import xml.etree.ElementTree as ET
from collections import defaultdict


def get_depart(elem):
    #Return departure time as float seconds. Handles both plain seconds and HH:MM:SS.
    val = elem.get("depart", "0")
    if ":" in val:
        parts = val.split(":")
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    return float(val)


def set_depart(elem, seconds, orig_fmt):
    #Write departure time back in the same format as the original.
    if ":" in orig_fmt:
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = seconds % 60
        elem.set("depart", f"{h:02d}:{m:02d}:{s:06.3f}")
    else:
        elem.set("depart", f"{seconds:.2f}")


def scale_trips(input_file, output_file, scale):
    tree = ET.parse(input_file)
    root = tree.getroot()

    # Separate routes and vehicles (vehicles reference routes by id)
    route_elems = sum(1 for e in root if e.tag == "route") #for printing out route amount
    vehicle_elems = [e for e in root if e.tag == "vehicle"]

    if not vehicle_elems:
        print("No <vehicle> elements found in the file.")
        return

    print(f"Found {len(vehicle_elems)} vehicle(s) referencing {route_elems} route(s).")
    print(f"Scale factor: {scale}x  ({'more' if scale > 1 else 'fewer'} vehicles)")

    # Group vehicles by 'route' attribute (GTFS trip_id)
    routes = defaultdict(list)
    no_route = []
    for veh in vehicle_elems:
        route_id = veh.get("route")
        if route_id:
            routes[route_id].append(veh)
        else:
            no_route.append(veh)

    if no_route:
        print(f"Warning: {len(no_route)} vehicle(s) have no 'route' attribute — they will be kept unchanged.")

    new_vehicles = []

    for route_id, vehs in routes.items():

        vehs_sorted = sorted(vehs, key=get_depart)
        n_orig = len(vehs_sorted)
        n_new = max(1, round(n_orig * scale))

        orig_departs = [get_depart(v) for v in vehs_sorted]
        t_start = orig_departs[0]
        t_end = orig_departs[-1]


        # Compute new evenly-spaced departure times within [t_start, t_end]
        #TODO: rethink logic. This could disrupt the ratio between vehicles during rush hour and vehicles during non-rush hour if
        #  there already is a change if frequency in the original timetables. Or create a flow for each route.
        if n_new == 1:
            new_departs = [t_start]
        else:
            step = (t_end - t_start) / (n_new - 1)
            if step < 1:
                step = 1800
            new_departs = [t_start + i * step for i in range(n_new)]


        orig_fmt = vehs_sorted[0].get("depart", "0")
        template = vehs_sorted[0]

        for idx, new_depart in enumerate(new_departs):
            new_veh = copy.deepcopy(template)

            # Update departure time
            set_depart(new_veh, new_depart, orig_fmt)

            # Assign unique id: keep original id for first n_orig, suffix duplicates
            if idx < n_orig:
                new_veh.set("id", vehs_sorted[idx].get("id", f"veh_{idx}"))
            else:
                new_veh.set("id", f"{template.get('id', 'veh')}__x{idx}")

            new_vehicles.append(new_veh)
        



    # Vehicles with no route attribute pass through unchanged
    new_vehicles.extend(no_route)

    # Sort all vehicles by route id time
    new_vehicles.sort(key=lambda v: v.get("route", ""))

    # Rebuild root: keep everything that is NOT a vehicle, then append scaled vehicles
    for veh in vehicle_elems:
        root.remove(veh)
    for veh in new_vehicles:
        root.append(veh)

    ET.indent(root, space="    ")
    tree.write(output_file, encoding="unicode", xml_declaration=True)
    print(f"Written {len(new_vehicles)} vehicle(s) (+ {route_elems} route(s) unchanged) to '{output_file}'.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("-i", "--input", required=True,
                        help="Input .rou.xml file (gtfs_publictransport.rou.xml)")
    parser.add_argument("-o", "--output", required=True,
                        help="Output .rou.xml file")
    parser.add_argument("-s", "--scale", type=float, required=True,
                        help="Scale factor (e.g. 1.5 = 50%% more, 2.0 = double, 0.5 = half)")
    args = parser.parse_args()

    if args.scale <= 0:
        print("Error: scale factor must be > 0.")
        return

    scale_trips(
        input_file = args.input,
        output_file = args.output,
        scale = args.scale,
    )


if __name__ == "__main__":
    main()
