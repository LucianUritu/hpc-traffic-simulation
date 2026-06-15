#written by ivars. Used it to run all the baseline runs on the cluster for the alternate demand models
#sets the environment
#goes to each demand models baseline dir
#submits the slurm job
#saves results


#!/bin/bash
set -eo pipefail

PROJECT=/data/i6405943/group-3-hpc
EXPERIMENTS=$PROJECT/experiments

PARTITION_TESTINGS=("partition-testing1" "partition-testing2" "partition-testing3" "partition-testing4")
RUNS=("run1" "run2" "run3")

for PT_NAME in "${PARTITION_TESTINGS[@]}"; do
    BASELINE_DIR=$EXPERIMENTS/$PT_NAME/baseline

    echo "----"
    echo "Running baseline for: $PT_NAME"
    echo "Baseline dir: $BASELINE_DIR"
    echo "----"

    cd "$BASELINE_DIR"

    for RUN in "${RUNS[@]}"; do
        if [[ -f "$RUN/baseline_result.json" ]]; then
            echo "$PT_NAME / baseline / $RUN already has baseline_result.json, skipping."
            continue
        fi

        
        echo "----"
        echo "Submitting $PT_NAME / baseline / $RUN"
        echo "----"

        rm -f baseline_result.json tripinfo.xml edgedata.xml stdout-sumo_baseline-*.out stderr-sumo_baseline-*.err

        if ! sbatch --wait run_baseline.slurm; then
            echo "ERROR: baseline Slurm job failed for $PT_NAME / $RUN"
            echo "Check logs in: $BASELINE_DIR"
            exit 1
        fi

        if [[ ! -f baseline_result.json ]]; then
            echo "ERROR: baseline_result.json was not created for $PT_NAME / $RUN"
            echo "Check logs in: $BASELINE_DIR"
            exit 1
        fi

        mkdir -p "$RUN"

        mv baseline_result.json "$RUN/"
        mv tripinfo.xml "$RUN/" 2>/dev/null || true
        mv edgedata.xml "$RUN/" 2>/dev/null || true

        rm -f stdout-sumo_baseline-*.out stderr-sumo_baseline-*.err

        echo "Saved successful baseline run to $BASELINE_DIR/$RUN"
    done
done

echo
echo "All baseline runs for partition-testing1 to partition-testing4 finished successfully."
