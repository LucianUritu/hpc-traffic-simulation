#Written by Ivars. Script that parses through all the subdirectories in the experiments directory and collects all the generated result files from the tripinfo and edgeinfo files results 

#!/bin/bash
set -eo pipefail
shopt -s nullglob

PROJECT=/data/i6405943/group-3-hpc
EXPERIMENTS=$PROJECT/experiments

OUT_DIR=${1:-$PROJECT/results_for_git}
ARCHIVE=$PROJECT/results_for_git.tar.gz

BASELINE_COUNT=0
MPI_COUNT=0

echo "Collecting result files into:"
echo "$OUT_DIR"
echo

rm -rf "$OUT_DIR"
mkdir -p "$OUT_DIR"

for PT_PATH in "$EXPERIMENTS"/partition-testing*; do
    PT_NAME=$(basename "$PT_PATH")

    echo "----"
    echo "Collecting from: $PT_NAME"
    echo "----"

    echo "Collecting baseline JSON result files..."
    for RUN_PATH in "$PT_PATH"/baseline/run*; do
        RUN_NAME=$(basename "$RUN_PATH")
        DEST=$OUT_DIR/$PT_NAME/baseline/$RUN_NAME

        if [[ -f "$RUN_PATH/baseline_result.json" ]]; then
            mkdir -p "$DEST"
            cp "$RUN_PATH/baseline_result.json" "$DEST/"
            BASELINE_COUNT=$((BASELINE_COUNT + 1))
            echo "Copied $PT_NAME / baseline / $RUN_NAME"
        fi
    done

    echo "Collecting MPI comparison/result files..."
    for ALGO_PATH in "$PT_PATH"/MPI/*; do
        ALGO_NAME=$(basename "$ALGO_PATH")

        for PART_PATH in "$ALGO_PATH"/*-part; do
            PART_NAME=$(basename "$PART_PATH")

            for RUN_PATH in "$PART_PATH"/run*; do
                RUN_NAME=$(basename "$RUN_PATH")
                DEST=$OUT_DIR/$PT_NAME/MPI/$ALGO_NAME/$PART_NAME/$RUN_NAME

                COPIED=0

                for FILE in comparison_tripinfo.csv comparison_edgedata.csv comparison.log result.json; do
                    if [[ -f "$RUN_PATH/$FILE" ]]; then
                        mkdir -p "$DEST"
                        cp "$RUN_PATH/$FILE" "$DEST/"
                        COPIED=1
                    fi
                done

                if [[ "$COPIED" -eq 1 ]]; then
                    MPI_COUNT=$((MPI_COUNT + 1))
                    echo "Copied $PT_NAME / $ALGO_NAME / $PART_NAME / $RUN_NAME"
                fi
            done
        done
    done

    echo
done

echo "Creating archive..."
rm -f "$ARCHIVE"
tar -czf "$ARCHIVE" -C "$(dirname "$OUT_DIR")" "$(basename "$OUT_DIR")"

echo "Done."
echo "Baseline runs copied: $BASELINE_COUNT"
echo "MPI run folders copied: $MPI_COUNT"
echo "Folder:"
echo "  $OUT_DIR"
echo "Archive:"
echo "  $ARCHIVE"