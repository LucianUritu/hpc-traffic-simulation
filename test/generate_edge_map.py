import argparse
import json
import math
from collections import defaultdict

from lxml import etree

"""
This is a tool that pasrses a sumo network and assings every edge to a partiton by sorting along the x or y acis into equal chunks. 
This file is sued to write kout edge_map.json and paeririon.json for testing of a previosus simualitonc coordinator.
This file is not active anymore due to our new parititioning algorihtms

Written by lars. 
"""


def parse_shape(shape_str):
    pts = []
    for token in shape_str.strip().split():
        x, y = token.split(",")
        pts.append((float(x), float(y)))
    return pts


def midpoint_x(shape_str):
    pts = parse_shape(shape_str)
    return sum(p[0] for p in pts) / len(pts)


def midpoint_y(shape_str):
    pts = parse_shape(shape_str)
    return sum(p[1] for p in pts) / len(pts)


def build_edge_map(net_xml_path, n_partitions, split_axis="x"):
    
    # Map every  edge to a partition 
    
    print(f"Parsing {net_xml_path}")
    root = etree.parse(net_xml_path).getroot()

    edges_with_shape = []
    edges_no_shape = []

    for edge in root.iter("edge"):
        if edge.get("function") == "internal":
            continue
        eid = edge.get("id")
        shape = edge.get("shape")
        if shape is None:
            lane = edge.find("lane")
            if lane is not None:
                shape = lane.get("shape")
        if shape:
            edges_with_shape.append((eid, shape))
        else:
            edges_no_shape.append(eid)

    print(f"  {len(edges_with_shape)} edges with geometry, "
          f"{len(edges_no_shape)} without (assigned to partition 0)")

    edge_map = {}

    if split_axis in ("x", "y"):
        coord_fn = midpoint_x if split_axis == "x" else midpoint_y
        sorted_edges = sorted(edges_with_shape, key=lambda t: coord_fn(t[1]))
        chunk = len(sorted_edges) / n_partitions
        for rank, (eid, _shape) in enumerate(sorted_edges):
            edge_map[eid] = min(int(rank / chunk), n_partitions - 1)

    elif split_axis == "xy":
        side = math.isqrt(n_partitions)
        if side * side != n_partitions:
            raise ValueError("split_axis='xy' needs n_partitions to be a perfect square")

        xs = [midpoint_x(s) for _, s in edges_with_shape]
        ys = [midpoint_y(s) for _, s in edges_with_shape]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        span_x = max_x - min_x or 1.0
        span_y = max_y - min_y or 1.0

        for (eid, _shape), x, y in zip(edges_with_shape, xs, ys):
            col = min(int((x - min_x) / span_x * side), side - 1)
            row = min(int((y - min_y) / span_y * side), side - 1)
            edge_map[eid] = row * side + col
    else:
        raise ValueError(f"Unknown split_axis '{split_axis}'")

    for eid in edges_no_shape:
        edge_map[eid] = 0

    return edge_map


def build_partition_json(edge_map, n_partitions):
    """Build the partition.json structure SimulationCoordinator reads."""
    partition_edges = defaultdict(list)
    for eid, pidx in edge_map.items():
        partition_edges[pidx].append(eid)

    partition_info_list = []
    for i in range(n_partitions):
        neighbors = []
        if i > 0:
            neighbors.append(i - 1)
        if i < n_partitions - 1:
            neighbors.append(i + 1)
        partition_info_list.append({
            "partitionIndex": i,
            "edgeCount": len(partition_edges[i]),
            "neighbors": neighbors,
        })

    return {
        "nPartitions": n_partitions,
        "partitionInfoList": partition_info_list,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Generate edge_map.json and partition.json from a SUMO net.xml")
    parser.add_argument("--net", default="maastricht_connected_net.xml",
                        help="Path to the SUMO .net.xml file")
    parser.add_argument("--n", type=int, default=2,
                        help="Number of partitions")
    parser.add_argument("--axis", choices=["x", "y", "xy"], default="x",
                        help="Axis to split on: x, y, or xy grid")
    parser.add_argument("--edge-map-out", default="edge_map.json")
    parser.add_argument("--partition-out", default="partition.json")
    args = parser.parse_args()

    edge_map = build_edge_map(args.net, args.n, args.axis)
    partition_cfg = build_partition_json(edge_map, args.n)

    with open(args.edge_map_out, "w") as f:
        json.dump(edge_map, f, indent=2)
    print(f"Written: {args.edge_map_out} ({len(edge_map)} edges)")

    with open(args.partition_out, "w") as f:
        json.dump(partition_cfg, f, indent=2)
    print(f"Written: {args.partition_out}")

    counts = {}
    for pidx in edge_map.values():
        counts[pidx] = counts.get(pidx, 0) + 1
    print("\nEdges per partition:")
    for pidx in sorted(counts):
        print(f"  Partition {pidx}: {counts[pidx]} edges")


if __name__ == "__main__":
    main()
