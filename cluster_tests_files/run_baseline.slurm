#!/bin/bash
#SBATCH --job-name=sumo_baseline
#SBATCH --output=stdout-%x-%j.out
#SBATCH --error=stderr-%x-%j.err
#SBATCH --time=00:10:00
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --partition=education
#SBATCH --account=education

set -eo pipefail

source /cvmfs/software.eessi.io/versions/2023.06/init/bash

module load GCCcore/13.2.0
module load Python/3.11.5-GCCcore-13.2.0
module load Xerces-C++/3.2.5-GCCcore-13.2.0

export SUMO_ROOT=/data/i6405943/software/sumo-install
export SUMO_HOME="$SUMO_ROOT/share/sumo"
export PATH="$SUMO_ROOT/bin:$PATH"

export GCC13_LIB=/cvmfs/software.eessi.io/versions/2023.06/software/linux/x86_64/amd/zen4/software/GCCcore/13.2.0/lib64
export LD_LIBRARY_PATH="$GCC13_LIB:$SUMO_ROOT/lib:$SUMO_ROOT/lib64:$EBROOTXERCESMINCPLUSPLUS/lib:${LD_LIBRARY_PATH:-}"

cd "$SLURM_SUBMIT_DIR"

START=$(date +%s.%N)

sumo -c simulation.sumocfg

END=$(date +%s.%N)

python - <<PY
import json

runtime = float("$END") - float("$START")

result = {
    "algorithm": "baseline",
    "partitions": 1,
    "runtime": runtime
}

with open("baseline_result.json", "w") as f:
    json.dump(result, f, indent=4)

print(json.dumps(result, indent=4))
PY
