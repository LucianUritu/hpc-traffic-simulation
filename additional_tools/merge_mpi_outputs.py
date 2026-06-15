#!/usr/bin/env python3
import argparse
import copy
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path


RANK_FILE_RE = re.compile(r"^(?P<prefix>.+)_(?P<rank>\d+)\.xml$")


TRIP_FLOAT_TOTALS = [
    "routeLength",
    "waitingTime",
    "stopTime",
    "timeLoss",
    "departDelay",
]

TRIP_INT_TOTALS = [
    "waitingCount",
    "rerouteNo",
]


def parse_args():
    parser = argparse.ArgumentParser(
        description="Merge per-rank SUMO edgedata/tripinfo outputs."
    )

    parser.add_argument(
        "input_dir",
        type=Path,
        help="Folder containing partition.json and rank XML outputs.",
    )

    parser.add_argument(
        "--partition-json",
        type=Path,
        default=None,
        help="Defaults to <input_dir>/partition.json.",
    )

    parser.add_argument("--edgedata-prefix", default="edgedata")
    parser.add_argument("--tripinfo-prefix", default="tripinfo")

    parser.add_argument("--out-edgedata", type=Path, default=None)
    parser.add_argument("--out-tripinfo", type=Path, default=None)

    parser.add_argument(
        "--time-tolerance",
        type=float,
        default=0.10,
        help="Small tolerance for matching neighbouring trip fragments.",
    )

    return parser.parse_args()


def as_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def as_int(value, default=0):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def edge_from_lane(lane_id):
    if not lane_id:
        return ""

    # SUMO lane ids are edgeId_laneIndex.
    return lane_id.rsplit("_", 1)[0]


def rank_from_path(path):
    match = RANK_FILE_RE.match(path.name)
    if match is None:
        return None

    return int(match.group("rank"))


def discover_rank_files(input_dir, prefix):
    files = []

    for path in input_dir.glob(f"{prefix}_*.xml"):
        rank = rank_from_path(path)
        if rank is not None:
            files.append((rank, path))

    return sorted(files)


def indent_xml(element, level=0):
    # Enough formatting to keep the output readable.
    current_indent = "\n" + level * "    "
    child_indent = "\n" + (level + 1) * "    "

    if len(element):
        if not element.text or not element.text.strip():
            element.text = child_indent

        for child in element:
            indent_xml(child, level + 1)

        if not child.tail or not child.tail.strip():
            child.tail = current_indent

    if level and (not element.tail or not element.tail.strip()):
        element.tail = current_indent


def write_xml(root, output_path):
    indent_xml(root)

    ET.ElementTree(root).write(
        output_path,
        encoding="UTF-8",
        xml_declaration=True,
    )


def load_partition_ownership(partition_json_path):
    with open(partition_json_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    owned_edges_by_rank = {}

    for partition in data["partitionInfoList"]:
        rank = int(partition["partitionIndex"])
        owned_edges = set()

        # For edge output we keep exactly what belongs to this partition:
        # internal edges plus border edges entering this partition.
        for edge in partition.get("insideEdges", []):
            owned_edges.add(edge["edgeID"])

        for edge in partition.get("incomingEdges", []):
            owned_edges.add(edge["edgeID"])

        owned_edges_by_rank[rank] = owned_edges

    return int(data["nPartitions"]), owned_edges_by_rank


def make_empty_root_like(xml_path):
    old_root = ET.parse(xml_path).getroot()
    return ET.Element(old_root.tag, old_root.attrib)


def interval_key(interval):
    return (
        interval.get("begin", ""),
        interval.get("end", ""),
        interval.get("id", ""),
    )


def merge_edgedata(input_dir, output_path, prefix, owned_edges_by_rank):
    ranked_files = discover_rank_files(input_dir, prefix)
    if not ranked_files:
        raise FileNotFoundError(f"No files found matching {prefix}_*.xml")

    merged_root = make_empty_root_like(ranked_files[0][1])
    intervals_by_key = {}

    copied_edges = 0
    skipped_edges = 0
    skipped_ranks = set()

    for rank, path in ranked_files:
        owned_edges = owned_edges_by_rank.get(rank)

        if owned_edges is None:
            skipped_ranks.add(rank)
            continue

        rank_root = ET.parse(path).getroot()

        for interval in rank_root.findall("interval"):
            key = interval_key(interval)

            if key not in intervals_by_key:
                intervals_by_key[key] = ET.SubElement(
                    merged_root,
                    "interval",
                    interval.attrib,
                )

            merged_interval = intervals_by_key[key]

            for edge in interval.findall("edge"):
                if edge.get("id") in owned_edges:
                    merged_interval.append(copy.deepcopy(edge))
                    copied_edges += 1
                else:
                    skipped_edges += 1

    write_xml(merged_root, output_path)

    return {
        "rank_files": len(ranked_files),
        "copied_edges": copied_edges,
        "skipped_edges": skipped_edges,
        "skipped_ranks": sorted(skipped_ranks),
    }


def is_ghost_trip(trip):
    trip_id = trip.get("id", "")
    return trip_id.startswith(("g_", "ghost_"))


def base_trip_id(trip_id):
    if trip_id.startswith("ghost_"):
        return trip_id[len("ghost_"):]

    if trip_id.startswith("g_"):
        return trip_id[2:]

    return trip_id

def trip_sort_key(trip):
    return (
        as_float(trip.get("depart")),
        as_float(trip.get("arrival")),
        trip.get("id", ""),
    )


def pick_trip_fragments(fragments, tolerance):
    """
    Keep a single timeline for one vehicle id.

    The MPI run may report the same real vehicle from more than one rank.
    If two fragments start at nearly the same time, the shorter one is usually
    the border fragment, so keep that and let later fragments extend the trip.
    """
    chosen = []

    for fragment in sorted(fragments, key=trip_sort_key):
        depart = as_float(fragment.get("depart"))
        arrival = as_float(fragment.get("arrival"))

        if not chosen:
            chosen.append(fragment)
            continue

        last = chosen[-1]
        last_depart = as_float(last.get("depart"))
        last_arrival = as_float(last.get("arrival"))

        starts_after_last = depart >= last_arrival - tolerance
        if starts_after_last:
            chosen.append(fragment)
            continue

        same_start = abs(depart - last_depart) <= tolerance
        ends_earlier = arrival < last_arrival - tolerance

        if same_start and ends_earlier:
            chosen[-1] = fragment

    return chosen


def sum_float_attr(fragments, attr):
    return sum(as_float(fragment.get(attr)) for fragment in fragments)


def sum_int_attr(fragments, attr):
    return sum(as_int(fragment.get(attr)) for fragment in fragments)


def set_if_present(target, source, attr):
    if attr in source.attrib:
        target.set(attr, source.get(attr))


def merge_one_trip(trip_id, fragments, tolerance):
    chosen = pick_trip_fragments(fragments, tolerance)
    if not chosen:
        return None

    first = chosen[0]
    last = chosen[-1]

    merged = copy.deepcopy(first)
    merged.set("id", trip_id)

    depart = min(as_float(fragment.get("depart")) for fragment in chosen)
    arrival = max(as_float(fragment.get("arrival")) for fragment in chosen)

    merged.set("depart", f"{depart:.2f}")
    merged.set("arrival", f"{arrival:.2f}")
    merged.set("duration", f"{arrival - depart:.2f}")

    for attr in TRIP_FLOAT_TOTALS:
        if any(attr in fragment.attrib for fragment in chosen):
            merged.set(attr, f"{sum_float_attr(chosen, attr):.2f}")

    for attr in TRIP_INT_TOTALS:
        if any(attr in fragment.attrib for fragment in chosen):
            merged.set(attr, str(sum_int_attr(chosen, attr)))

    # Start values come from the first fragment, end values from the last.
    for attr in ["departLane", "departPos", "departSpeed"]:
        set_if_present(merged, first, attr)

    for attr in ["arrivalLane", "arrivalPos", "arrivalSpeed"]:
        set_if_present(merged, last, attr)

    merged.set("devices", f"tripinfo_{trip_id}")
    merged.set("mergedFragments", str(len(chosen)))

    if any(fragment.get("vaporized") for fragment in chosen):
        merged.set("vaporized", "traci")
    else:
        merged.set("vaporized", "")

    return merged


def collect_trip_fragments(ranked_files):
    fragments_by_id = defaultdict(list)

    real_rows = 0
    ghost_rows = 0

    for _, path in ranked_files:
        root = ET.parse(path).getroot()

        for trip in root.findall("tripinfo"):
            trip_id = trip.get("id", "")

            # Ghost vehicles are mirrors used for MPI boundary behaviour.
            # Counting them as normal trips would double-count.
            if is_ghost_trip(trip):
                ghost_rows += 1
                continue

            fragments_by_id[base_trip_id(trip_id)].append(copy.deepcopy(trip))
            real_rows += 1

    return fragments_by_id, real_rows, ghost_rows


def merge_tripinfo(input_dir, output_path, prefix, tolerance):
    ranked_files = discover_rank_files(input_dir, prefix)
    if not ranked_files:
        raise FileNotFoundError(f"No files found matching {prefix}_*.xml")

    merged_root = make_empty_root_like(ranked_files[0][1])
    fragments_by_id, real_rows, ghost_rows = collect_trip_fragments(ranked_files)

    merged_trips = []

    for trip_id, fragments in fragments_by_id.items():
        merged = merge_one_trip(trip_id, fragments, tolerance)
        if merged is not None:
            merged_trips.append(merged)

    for trip in sorted(merged_trips, key=trip_sort_key):
        merged_root.append(trip)

    write_xml(merged_root, output_path)

    return {
        "rank_files": len(ranked_files),
        "real_rows": real_rows,
        "ghost_rows_ignored": ghost_rows,
        "merged_trips": len(merged_trips),
    }


def print_stats(edge_stats, trip_stats, out_edgedata, out_tripinfo):
    print(f"Wrote {out_edgedata}")
    print(f"  edge stats: {edge_stats}")

    print(f"Wrote {out_tripinfo}")
    print(f"  trip stats: {trip_stats}")


def warn_about_mismatched_partitions(n_partitions, edge_stats, trip_stats):
    rank_file_count = max(edge_stats["rank_files"], trip_stats["rank_files"])

    if n_partitions != rank_file_count:
        print(
            "WARNING: partition.json says nPartitions="
            f"{n_partitions}, but found {rank_file_count} rank output files. "
            "Regenerate partition.json for the same MPI size before trusting edgedata merge.",
            file=sys.stderr,
        )

    if edge_stats["skipped_ranks"]:
        print(
            "WARNING: skipped edgedata ranks missing from partition.json: "
            f"{edge_stats['skipped_ranks']}",
            file=sys.stderr,
        )


def main():
    args = parse_args()

    input_dir = args.input_dir
    partition_json = args.partition_json or input_dir / "partition.json"

    out_edgedata = args.out_edgedata or input_dir / "edgedata_merged.xml"
    out_tripinfo = args.out_tripinfo or input_dir / "tripinfo_merged.xml"

    n_partitions, owned_edges_by_rank = load_partition_ownership(partition_json)

    edge_stats = merge_edgedata(
        input_dir=input_dir,
        output_path=out_edgedata,
        prefix=args.edgedata_prefix,
        owned_edges_by_rank=owned_edges_by_rank,
    )

    trip_stats = merge_tripinfo(
        input_dir=input_dir,
        output_path=out_tripinfo,
        prefix=args.tripinfo_prefix,
        tolerance=args.time_tolerance,
    )

    print_stats(edge_stats, trip_stats, out_edgedata, out_tripinfo)
    warn_about_mismatched_partitions(n_partitions, edge_stats, trip_stats)


if __name__ == "__main__":
    main()