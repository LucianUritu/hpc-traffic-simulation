"""

Runs N independent SUMO simulations in parallel, each with a different random demand seed. 
Collects edgedata.xml and tripinfo.xml per run.

Usage:
    python run_monte_carlo.py --runs 100 --cores 8

"""

import argparse
import os
import subprocess
import time
import csv
from concurrent.futures import ProcessPoolExecutor, as_completed
from generate_demand import generate

sumo = "/Users/davidjimenezlorenzo/group-3-hpc/.venv/bin/sumo"
net_loc = "/Users/davidjimenezlorenzo/group-3-hpc/src/maastricht_connected.net.xml"
output_loc = "/Users/davidjimenezlorenzo/group-3-hpc/mc_output_200"

begin = 0
end = 3600

def run_single(seed: int) -> dict:
    """Generate demand and run one SUMO simulation."""
    run_dir = os.path.join(output_loc, f"run_{seed:03d}")
    os.makedirs(run_dir, exist_ok=True)

    routes_path = os.path.join(run_dir, "routes.rou.xml")
    edgedata_path = os.path.join(run_dir, "edgedata.xml")
    tripinfo_path = os.path.join(run_dir, "tripinfo.xml")
    log_path = os.path.join(run_dir, "sumo.log")

    #generate randomized demand
    generate(seed, routes_path)

    #run SUMO
    cmd = [
        sumo,
        "--net-file",net_loc,
        "--route-files",routes_path,
        "--edgedata-output",edgedata_path,
        "--tripinfo-output",tripinfo_path,
        "--begin",str(begin ),
        "--end",str(end),
        "--no-warnings","true",
        "--no-step-log","true",
        "--duration-log.statistics","false",
    ]

    t_start = time.perf_counter()
    with open(log_path, "w") as logf: result = subprocess.run(cmd, stdout=logf, stderr=logf)
    t_end = time.perf_counter()

    if result.returncode == 0:
        status = "ok" 
    else: 
        f"error({result.returncode})"
        
    elapsed = t_end - t_start

    print(f"run {seed:03d} {status} in {elapsed:.1f}s")
    return {"seed": seed, "status": status, "elapsed": elapsed, "run_dir": run_dir}


def run_batch(n_runs: int, n_cores: int) -> list:
    """
    blame: david jimenez lorenzo
    Run n_runs simulations across n_cores workers.
    syntax to run the simulation was suggested by ai.
    """
    seeds = list(range(n_runs))
    results = []

    t_batch_start = time.perf_counter()
    with ProcessPoolExecutor(max_workers=n_cores) as executor:
        futures = {executor.submit(run_single, s): s for s in seeds}
        for future in as_completed(futures):
            results.append(future.result())
    t_batch_end = time.perf_counter()

    total = t_batch_end - t_batch_start
    print(f"batch {n_runs} runs on {n_cores} cores: {total:.1f}s total")
    return results, total


def run_speedup_experiment(n_runs: int, core_counts: list) -> None:
    """
    blame: david jimenez lorenzo
    Run the same n_runs at each core count and record wall-clock time.
    Used to generate the speedup curve for RQ3.
    """
    timings = []
    for n_cores in core_counts:
        print(f"Speedup: {n_cores} cores, {n_runs} runs")
        _, total = run_batch(n_runs, n_cores)
        timings.append({"cores": n_cores, "wall_time_s": round(total, 2),"speedup": None})

    #Compute speedup relative to 1 core
    base = None
    for t in timings:
        if t["cores"] == 1:
            base = t["wall_time_s"]
            break    
    
    for t in timings:
        t["speedup"] = round(base / t["wall_time_s"], 3)

    timings_path = os.path.join(output_loc, "timings.csv")
    with open(timings_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["cores", "wall_time_s", "speedup"])
        writer.writeheader()
        writer.writerows(timings)

    print(f"Speedup results saved to {timings_path}")
    for t in timings:
        print(f"{t['cores']:2d} cores: {t['wall_time_s']:.1f}s  speedup={t['speedup']}x")


def main():
    """
    parser logic as usual gen with ai since im not familiar, by the end of this project im gonna recite it from memory :)
    """
    parser = argparse.ArgumentParser(description="RQ2 Monte Carlo runner")
    parser.add_argument("--runs",type=int, default=100, help="Number of Monte Carlo simulations (default: 100)")
    parser.add_argument("--cores",type=int, default=8,help="Number of parallel cores (default: 8)")
    parser.add_argument("--speedup",action="store_true", help="Run speedup experiment across core counts 1,2,4,8,16")
    args = parser.parse_args()

    os.makedirs(output_loc, exist_ok=True)

    if args.speedup:
        core_counts = []
        for c in [1, 2, 4, 8, 16, 32]:
            if c <= os.cpu_count():
                core_counts.append(c)
        run_speedup_experiment(args.runs, core_counts)
    else:
        print("Starting " + str(args.runs) + " Monte Carlo runs on " + str(args.cores) + " cores")
        results, _ = run_batch(args.runs, args.cores)

        # Save run summary
        summary_path = os.path.join(output_loc, "run_summary.csv")
        with open(summary_path, "w", newline="") as f:
            writer = csv.DictWriter(f,
                fieldnames=["seed", "status", "elapsed", "run_dir"])
            writer.writeheader()
            writer.writerows(results)

        ok = 0
        for r in results:
            if r["status"] == "ok":
                ok += 1
                
        print(f"Done: {ok}/{args.runs} runs succeeded.")
        print(f"Summary: {summary_path}")

if __name__ == "__main__":
    main()