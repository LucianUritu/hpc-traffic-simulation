#Written by Ivars. used it to get rid of the partiel results from compare_serial_vs_parallel.py after it crashed midrun

#!/bin/bash
set -eo pipefail

PROJECT=/data/i6405943/group-3-hpc
EXPERIMENTS=$PROJECT/experiments

echo "Deleting previous comparison output files under:"
echo "$EXPERIMENTS"

find "$EXPERIMENTS" -path "*/MPI/*" -type f \( \
    -name "comparison_tripinfo.csv" -o \
    -name "comparison_edgedata.csv" -o \
    -name "comparison.log" \
\) -print -delete

echo
echo "Done deleting comparison files."
