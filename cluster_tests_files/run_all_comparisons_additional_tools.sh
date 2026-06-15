#written by Ivars. Used to run the comparison tool on the results of all the experiment runs
#parses through all experiments directory subdirs and runs the tool on each runs directory

#!/bin/bash
set -eo pipefail
shopt -s nullglob

PROJECT=/data/i6405943/group-3-hpc
EXPERIMENTS=$PROJECT/experiments
COMPARATOR=$PROJECT/additional_tools/Compare_serial_vs_parallel.py

PARTITION_TESTINGS=("partition-testing" "partition-testing1" "partition-testing2" "partition-testing3" "partition-testing4")
RUNS=("run1" "run2" "run3")

for PT_NAME in "${PARTITION_TESTINGS[@]}"; do
    PT=$EXPERIMENTS/$PT_NAME

    echo "-----"
    echo "Comparing demand folder: $PT_NAME"
    echo "-----"

    for ALGO_PATH in "$PT"/MPI/*; do
        ALGO_DIR=$(basename "$ALGO_PATH")

        for PART_PATH in "$ALGO_PATH"/*-part; do
            PART_DIR=$(basename "$PART_PATH")
            N=${PART_DIR%-part}

            for RUN in "${RUNS[@]}"; do
                BASE_RUN=$PT/baseline/$RUN
                PAR_RUN=$PART_PATH/$RUN

                
                echo "-----"
                echo "PT=$PT_NAME | ALGO=$ALGO_DIR | N=$N | RUN=$RUN"
                echo "Baseline: $BASE_RUN"
                echo "Parallel: $PAR_RUN"
                echo "-----"

                python "$COMPARATOR" \
                    --serial-trip "$BASE_RUN/tripinfo.xml" \
                    --serial-edge "$BASE_RUN/edgedata.xml" \
                    --parallel-dir "$PAR_RUN" \
                    --n-partitions "$N" \
                    --out-trip "$PAR_RUN/comparison_tripinfo.csv" \
                    --out-edge "$PAR_RUN/comparison_edgedata.csv" \
                    > "$PAR_RUN/comparison.log" 2>&1

                echo "Saved:"
                echo "  $PAR_RUN/comparison_tripinfo.csv"
                echo "  $PAR_RUN/comparison_edgedata.csv"
                echo "  $PAR_RUN/comparison.log"
            done
        done
    done
done

echo
echo "All comparisons finished."
