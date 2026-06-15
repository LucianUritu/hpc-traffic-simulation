"""
analyze_results.py
Parses all Monte Carlo run outputs, computes per-edge congestion score builds the bottleneck frequency map, and plots:
  1. Bottleneck frequency bar chart 
  2. Speedup curve 
Usage:
    python analyze_results.py
"""

import os
import csv
import sys
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from collections import defaultdict

SRC_DIR = "/Users/davidjimenezlorenzo/group-3-hpc/src"
OUTPUT_DIR = "/Users/davidjimenezlorenzo/group-3-hpc/mc_output_200"

from bottleneckDetection import parse_osm_file, get_congestion

BASELINE_TOP5 = [
    "-7127031#0",
    "-7127031#1",
    "7127031#1",
    "47307823#1",
    "7127031#0",
]

# An edge is flagged as a bottleneck in a run if it appears in the top-5 by congestion_score for that run
TOP_N = 5

def get_top_bottlenecks(edgedata_path, n=TOP_N):
    """
    blame: david
    Run pipeline as bottleneckDetection.detect_bottlenecks() but return the top-n edge IDs and their scores 
    Returns list of (edge_id, congestion_score) tuples
    """
    df = parse_osm_file(edgedata_path)
    if df is None or df.empty:
        return []

    df = df[df['sampledSeconds'] > 0]
    if df.empty:
        return []

    df = get_congestion(df)
    top = df.nlargest(n, 'congestion_score')

    result = []
    for _, row in top.iterrows():
        result.append((row['edge_id'], float(row['congestion_score'])))
    return result


def build_frequency_map():
    """
    blame: david
    For each run, get the top-5 bottlenecks and count how often each edge appears across all runs.
    Returns (appearance_counts, score_accumulator, n_runs_parsed).
    """
    appearance_counts = defaultdict(int)  
    score_accumulator = defaultdict(list)  
    
    run_dirs = os.listdir(OUTPUT_DIR)

    n_runs = 0
    for run_dir in run_dirs:
        edgedata_path = os.path.join(OUTPUT_DIR, run_dir, "edgedata.xml")
        if not os.path.exists(edgedata_path):
            print("missing edgedata in" + run_dir + ",skipping")
            continue

        top_bottlenecks = get_top_bottlenecks(edgedata_path)
        if not top_bottlenecks:
            print("no bottlenecks parsed in " + run_dir + ", skipping")
            continue

        for edge_id, score in top_bottlenecks:
            appearance_counts[edge_id] += 1
            score_accumulator[edge_id].append(score)
        n_runs += 1

    print("Parsed " + str(n_runs) + " runs successfully")
    print("Unique edges that appeared in top-5 across all runs: " + str(len(appearance_counts)))
    return appearance_counts, score_accumulator, n_runs


def save_frequency_map(appearance_counts, score_accumulator, n_runs):
    """
    blame: david
    Write frequency_map.csv sorted by frequency descending.
    """
    rows = []
    for edge_id, count in appearance_counts.items():
        scores = score_accumulator[edge_id]
        rows.append({
            "edge_id": edge_id,
            "top5_appearances": count,
            "frequency_pct": round(100.0 * count / n_runs, 2),
            "mean_score": round(np.mean(scores), 4),
            "std_score":round(np.std(scores),  4),
            "is_baseline_top5": edge_id in BASELINE_TOP5,
        })

    rows.sort(key=lambda r: r["frequency_pct"], reverse=True)

    out_path = os.path.join(OUTPUT_DIR, "frequency_map.csv")
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "edge_id", "top5_appearances", "frequency_pct",
            "mean_score", "std_score", "is_baseline_top5"
        ])
        writer.writeheader()
        writer.writerows(rows)

    print("Frequency map saved: " + out_path)
    print("Top 10 most consistently congested edges:")
    for r in rows[:10]:
        if r["is_baseline_top5"]:
             marker = "BASELINE TOP5"
        else:
            ""
        #formatting suggested by AI. Looks nicer :)
        print(r["edge_id"].ljust(25) + "  " + str(r["frequency_pct"]).rjust(5) + "% of runs" + marker)
    return rows


def plot_frequency_map(rows, n_runs):
    """
    blame: david
    Bar chart: all edges that appeared in top-5 at least once, sorted by frequency.
    disclaimer: how to produce this stuff and examples were generated in order to finalize this version 
    """
    
    plot_rows = []
    for r in rows:
        if r["top5_appearances"] >= 2:
            plot_rows.append(r)
    plot_rows = plot_rows[:30]

    labels = []
    for r in plot_rows:
        labels.append(r["edge_id"])

    freqs = []
    for r in plot_rows:
        freqs.append(r["frequency_pct"])

    is_top5 = []
    for r in plot_rows:
        is_top5.append(r["is_baseline_top5"])

    colors = []
    for t in is_top5:
        if t:
            colors.append("#e74c3c")
        else:
            colors.append("#3498db")
    

    fig, ax = plt.subplots(figsize=(14, max(6, len(labels) * 0.35)))
    ax.barh(labels[::-1], freqs[::-1], color=colors[::-1], edgecolor="white")

    ax.axvline(x=50, color="orange", linestyle="--", linewidth=1.5, label="50% frequency")

    legend_elements = [
        mpatches.Patch(facecolor="#e74c3c", label="RQ1 Baseline Top-5 bottleneck"),
        mpatches.Patch(facecolor="#3498db", label="Other congested edge"),
    ]
    ax.legend(handles=legend_elements, loc="lower right", fontsize=10)

    ax.set_xlabel("Appeared in top-5 bottlenecks in X% of Monte Carlo runs", fontsize=12)
    ax.set_title(
        "Bottleneck Frequency Map " + str(n_runs) + " Monte Carlo runs\n" + "(top-" + str(TOP_N) +
        " bottlenecks per run, same scoring as RQ1)",
        fontsize=13
    )
    ax.set_xlim(0, 110)
    ax.grid(axis="x", alpha=0.3)

    plt.tight_layout()
    out_path = os.path.join(OUTPUT_DIR, "bottleneck_frequency.png")
    plt.savefig(out_path, dpi=150)
    plt.close()

def plot_speedup_curve():
    """
    blame: david
    Plot speedup vs core count from timings.csv with Amdahl's Law overlay.
    disclaimer: this as well as the bar has a lot of AI help since im not familiar with plotting graphs on python 
    """
    timings_path = os.path.join(OUTPUT_DIR, "timings.csv")
    if not os.path.exists(timings_path):
        print("No timings.csv found ")
        return

    cores= [] 
    speedups = [] 
    wall_times = []
    with open(timings_path) as f:
        for row in csv.DictReader(f):
            cores.append(int(row["cores"]))
            speedups.append(float(row["speedup"]))
            wall_times.append(float(row["wall_time_s"]))

    try:
        from scipy.optimize import curve_fit

        def amdahl_law(n, p):
            return 1.0 / (p + (1.0 - p) / np.array(n, dtype=float))

        popt, _ = curve_fit(amdahl_law, cores, speedups, p0=[0.05], bounds=(0, 1))
        p_serial = popt[0]
        amdahl_label = "Amdahl fit serial fraction = " + str(round(p_serial, 3)) + ":)"
    
    except Exception:
        p_serial = None
        amdahl_label = None

    #this section is ai for the most part, since i believ this is just syntax maxxing (225-253)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

    ax1.plot(cores, speedups, "o-", color="#2ecc71", linewidth=2,
             markersize=8, label="Observed speedup")
    ax1.plot(cores, cores, "--", color="gray", linewidth=1, label="Ideal linear speedup")
    if p_serial is not None:
        smooth = np.linspace(1, max(cores), 200)
        ax1.plot(smooth, amdahl_law(smooth, p_serial), ":", color="#e74c3c",
                 linewidth=2, label=amdahl_label)
    ax1.set_xlabel("Number of cores", fontsize=12)
    ax1.set_ylabel("Speedup (vs 1 core)", fontsize=12)
    ax1.set_title("Speedup Curve — Monte Carlo Batch", fontsize=13)
    ax1.legend(fontsize=9)
    ax1.grid(alpha=0.3)
    ax1.set_xticks(cores)

    ax2.plot(cores, wall_times, "s-", color="#3498db", linewidth=2, markersize=8)
    ax2.set_xlabel("Number of cores", fontsize=12)
    ax2.set_ylabel("Wall-clock time (s)", fontsize=12)
    ax2.set_title("Wall-clock Time vs Core Count", fontsize=13)
    ax2.grid(alpha=0.3)
    ax2.set_xticks(cores)

    plt.tight_layout()
    out_path = os.path.join(OUTPUT_DIR, "speedup_curve.png")
    plt.savefig(out_path, dpi=150)
    plt.close()
    print("Speedup curve saved: " + out_path)


def main():
    print("RQ2 Analysis Bottleneck Frequency Map")

    appearance_counts, score_accumulator, n_runs = build_frequency_map()

    if n_runs == 0:
        print("No completed runs found.")
        return

    rows = save_frequency_map(appearance_counts, score_accumulator, n_runs)
    plot_frequency_map(rows, n_runs)
    plot_speedup_curve()

    print("Baseline Top-5 Robustness Summary")
    for edge_id in BASELINE_TOP5:
        count = appearance_counts.get(edge_id, 0)
        freq = 100.0 * count / n_runs
        scores = score_accumulator.get(edge_id, [])
        mean_s = np.mean(scores) if scores else 0.0
        print(edge_id.ljust(25) + " in top-5 in " + str(round(freq, 1)).rjust(5) + "% of runs  " +
        "(mean score when present = " + str(round(mean_s, 3)) + ")")

if __name__ == "__main__":
    main()