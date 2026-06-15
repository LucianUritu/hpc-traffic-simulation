"""
substitute_vehicles.py — Remove car trips whose routes overlap with bus corridors.

This script identifies car trips that are sufficiently served by the bus network and removes them from the sim.

A car trip is considered substitutable if: A significant fraction of its route edges are covered by any bus lane

Workflow:
  1. Parse bus corridors from the bus routes file
  2. Parse car trips from the routes file
  3. For each car trip, compute what fraction of its edges are covered by any bus corridor
  4. Remove car trips above the overlap threshold
  5. Write the cleaned car routes file

Usage:
    python route_scoring.py \
        -r routes.rou.xml \
        -b maastricht_bus_routes.rou.xml \
        -o routes_substituted.rou.xml \
        --overlap-ratio 0.3
"""

import argparse
import xml.etree.ElementTree as ET



def parse_bus_corridors(bus_routes_file):
    """
    blame: david
    Parse the bus routes file and return a dict of
    {route_id -> set of edge IDs} for each bus lane.
    """
    tree = ET.parse(bus_routes_file)
    root = tree.getroot()

    corridors = {}
    for route in root.findall("route"):
        rid  = route.get("id", "")
        edges_str = route.get("edges", "")
        if edges_str.strip():
            corridors[rid] = set(edges_str.split())

    print(f"Parsed {len(corridors)} bus corridor(s) from {bus_routes_file}")
    return corridors


def parse_vehicles(routes_file):
    """
    blame: david
    Return (tree, root, list of vehicle elements).
    """
    tree = ET.parse(routes_file)
    root = tree.getroot()
    vehicles = [e for e in root if e.tag == "vehicle"]
    print(f"Parsed {len(vehicles)} vehicle from {routes_file}")
    return tree, root, vehicles


def get_vehicle_edges(vehicle_elem):
    """
    blame: david
    Return the list of edge IDs from a vehicle's inline <route> child
    """
    route_child = vehicle_elem.find("route")
    if route_child is None:
        return []
    edges_str = route_child.get("edges", "")
    
    if edges_str.strip():
        return edges_str.split()
    else:
        return []




def max_corridor_overlap(vehicle_edges, corridors):
    """
    blame: david
    Return the maximum overlap ratio between a vehicle's route and any bus corridor.
    This tells us: what fraction of this car trip is served by a bus?
    """
    if not vehicle_edges:
        return 0.0

    vehicle_edge_set = set(vehicle_edges)
    best_overlap = 0.0

    for corridor_edges in corridors.values():
        shared  = len(vehicle_edge_set & corridor_edges)
        overlap = shared / len(vehicle_edges)
        if overlap > best_overlap:
            best_overlap = overlap

    return best_overlap


def substitute(routes_file, bus_routes_file, output_file, overlap_ratio, dry_run):
    """
    blame: david
    DISCLAIMER: the bar graph generation was AI's idea, im not that imaginative
    """

    corridors = parse_bus_corridors(bus_routes_file)

    all_bus_edges = set()
    for edges in corridors.values():
        all_bus_edges |= edges
    print(f"Total unique bus corridor edges: {len(all_bus_edges)}")

    tree, root, vehicles = parse_vehicles(routes_file)

    to_remove = []
    to_keep = []
    overlap_scores = []

    #Determine wether a vehicle is to be kept or to be removed
    for veh in vehicles:
        veh_edges = get_vehicle_edges(veh)
        overlap = max_corridor_overlap(veh_edges, corridors)
        overlap_scores.append(overlap)
        if overlap >= overlap_ratio:
            to_remove.append(veh)
        else:
            to_keep.append(veh)

    total = len(vehicles)
    n_remove = len(to_remove)
    n_keep = len(to_keep)

    print(f"Overlap threshold: {overlap_ratio:.0%}")
    print(f"Vehicles to remove: {n_remove} / {total} ({n_remove/total*100:.1f}%)")
    print(f"Vehicles to keep: {n_keep} / {total} ({n_keep/total*100:.1f}%)")

    # Print overlap distribution
    buckets = [0, 0, 0, 0, 0] 
    
    for s in overlap_scores:
        buckets[min(int(s * 5), 4)] = 1 + buckets[min(int(s * 5), 4)] 

    print("Overlap distribution:")
    labels = ["0-20%", "20-40%", "40-60%", "60-80%", "80-100%"]
    for label, count in zip(labels, buckets):
        bar = "█" * (count // 10)
        print(f"  {label}: {count:4d} {bar}")

    if dry_run:
        print("Dry run")
        return

    for veh in to_remove:
        root.remove(veh)

    ET.indent(root, space="    ")
    tree.write(output_file, encoding="unicode", xml_declaration=True)
    print(f"Cleaned routes written to {output_file}")

def main():
    """
    blame: david
    DISCLAIMER: this argument stuff is new to me soooo AI helped me out
    """
    parser = argparse.ArgumentParser(
        description="Remove car trips whose routes are overlap with bus corridors."
    )
    parser.add_argument("-r", "--routes",      required=True, help="Car routes file (routes.rou.xml from duarouter)")
    parser.add_argument("-b", "--bus-routes",  required=True, help="Bus routes file (maastricht_bus_routes.rou.xml)")
    parser.add_argument("-o", "--output",      default="routes_substituted.rou.xml", help="Output cleaned car routes file (default: routes_substituted.rou.xml)")
    parser.add_argument("--overlap-ratio",     type=float, default=0.3, help="Fraction of car trip edges that must overlap a bus corridor " "to substitute that trip (default: 0.3 = 30%%)")
    parser.add_argument("--dry-run",           action="store_true", help="Print statistics without writing output.")
    args = parser.parse_args()

    if not 0 < args.overlap_ratio <= 1.0:
        print("Error: overlap ratio must be between 0 and 1")
        return

    substitute(
        routes_file     = args.routes,
        bus_routes_file = args.bus_routes,
        output_file     = args.output,
        overlap_ratio   = args.overlap_ratio,
        dry_run         = args.dry_run,
    )


if __name__ == "__main__":
    main()
