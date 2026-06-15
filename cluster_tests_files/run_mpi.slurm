


#!/bin/bash
#SBATCH --job-name=sumo_kd_2
#SBATCH --output=stdout-%x-%j.out
#SBATCH --error=stderr-%x-%j.err
#SBATCH --time=00:20:00
#SBATCH --nodes=1
#SBATCH --ntasks=2
#SBATCH --ntasks-per-node=2
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --partition=education
#SBATCH --account=education

set -eo pipefail

source /cvmfs/software.eessi.io/versions/2023.06/init/bash

module load GCCcore/13.2.0
module load Python/3.11.5-GCCcore-13.2.0
module load OpenMPI/4.1.6-GCC-13.2.0
module load CMake/3.27.6-GCCcore-13.2.0
module load Xerces-C++/3.2.5-GCCcore-13.2.0
module load METIS/5.1.0-GCCcore-13.2.0
module load nlohmann_json/3.11.3-GCCcore-13.2.0

export SUMO_ROOT=/data/i6405943/software/sumo-install
export SUMO_HOME="$SUMO_ROOT/share/sumo"
export PATH="$SUMO_ROOT/bin:$PATH"

export GCC13_LIB=/cvmfs/software.eessi.io/versions/2023.06/software/linux/x86_64/amd/zen4/software/GCCcore/13.2.0/lib64
export LD_LIBRARY_PATH="$GCC13_LIB:$SUMO_ROOT/lib:$SUMO_ROOT/lib64:$EBROOTXERCESMINCPLUSPLUS/lib:${LD_LIBRARY_PATH:-}"

cd "/data/i6405943/group-3-hpc/experiments/partition-testing/MPI/KD/2-part"

export OMPI_MCA_pml=ob1
export OMPI_MCA_btl=self,vader,tcp

EXEC=/data/i6405943/group-3-hpc/mpi_scripts/bin/simple_simulation
CONFIG=/data/i6405943/group-3-hpc/experiments/partition-testing/MPI/KD/2-part/mpi_config.json

mpirun -np 2 "$EXEC" "$CONFIG"
