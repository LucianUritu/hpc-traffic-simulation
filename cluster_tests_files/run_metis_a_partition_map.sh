#written by ivars. Used to run all the experiment runs on the cluster for the partitioning agorithm Antek provided
#sets the environment
#creates the specific MPI spatial-partitioning algorithms experiment folder and copies the baseline files
#runs route extraction
#writes the simulation.sumocfg file
#runs the partitioning algorithm
#creates mpi_config.json
#creates the MPI Slurm job 
#submits the slurm job
#saves results

#!/bin/bash
set -eo pipefail

PROJECT=/data/i6405943/group-3-hpc
EXPERIMENTS=$PROJECT/experiments

PARTITION_TESTINGS=("partition-testing" "partition-testing1" "partition-testing2" "partition-testing3" "partition-testing4")
PARTITION_COUNTS=(2 4 8 16 32)
RUNS=(1 2 3)

source /cvmfs/software.eessi.io/versions/2023.06/init/bash

module load GCCcore/13.2.0
module load Python/3.11.5-GCCcore-13.2.0
module load OpenMPI/4.1.6-GCC-13.2.0
module load CMake/3.27.6-GCCcore-13.2.0
module load Xerces-C++/3.2.5-GCCcore-13.2.0
module load METIS/5.1.0-GCCcore-13.2.0
module load nlohmann_json/3.11.3-GCCcore-13.2.0

source "$PROJECT/.venv/bin/activate"

export SUMO_ROOT=/data/i6405943/software/sumo-install
export SUMO_HOME="$SUMO_ROOT/share/sumo"
export PATH="$SUMO_ROOT/bin:$PATH"

export GCC13_LIB=/cvmfs/software.eessi.io/versions/2023.06/software/linux/x86_64/amd/zen4/software/GCCcore/13.2.0/lib64
export LD_LIBRARY_PATH="$GCC13_LIB:$SUMO_ROOT/lib:$SUMO_ROOT/lib64:$EBROOTXERCESMINCPLUSPLUS/lib:${LD_LIBRARY_PATH:-}"

export PYTHONPATH="$SUMO_HOME/tools:$PROJECT/additional_tools:${PYTHONPATH:-}"

EXEC=$PROJECT/mpi_scripts/bin/simple_simulation

for PT_NAME in "${PARTITION_TESTINGS[@]}"; do
    PT=$EXPERIMENTS/$PT_NAME

    echo "----"
    echo "Demand folder: $PT_NAME"
    echo "----"

    for N in "${PARTITION_COUNTS[@]}"; do
        EXP=$PT/MPI/METIS_A/${N}-part

        echo "----"
        echo "Preparing $PT_NAME / METIS_A / ${N}-part"
        echo "EXP=$EXP"
        echo "----"

        mkdir -p "$EXP"

        cp "$PT/baseline/maastricht_connected.net.xml" "$EXP/"
        cp "$PT/baseline/routes.rou.xml" "$EXP/"
        cp "$PT/baseline/simulation.sumocfg" "$EXP/METIS_A.sumocfg"

        cd "$EXP"

        rm -f result.json edgedata_*.xml tripinfo_*.xml stdout-sumo_*.out stderr-sumo_*.err

        echo "Running route extraction..."
        python "$PROJECT/additional_tools/routes_extraction.py" routes.rou.xml

        echo "Writing MPI simulation.sumocfg..."
        cat > simulation.sumocfg <<'XML'
<configuration>
    <input>
        <net-file value="maastricht_connected.net.xml"/>
        <route-files value="test_routes.rou.xml"/>
    </input>
    <time>
        <step-length value="0.05"/>
        <begin value="0"/>
        <end value="3600"/>
    </time>
    <output>
        <tripinfo-output value="tripinfo.xml"/>
        <edgedata-output value="edgedata.xml"/>
    </output>
    <processing>
        <collision.action value="none"/>
    </processing>
    <report>
        <no-warnings value="true"/>
        <verbose value="false"/>
    </report>
</configuration>
XML

        echo "Running partition_map.py: METIS_A partitions=$N"
        PYTHONPATH="$PROJECT/additional_tools:$SUMO_HOME/tools:$PYTHONPATH" \
            python "$PROJECT/additional_tools/partition_map.py" simulation.sumocfg "$N"

        echo "Writing mpi_config.json..."
        cat > mpi_config.json <<JSON
{
  "config_root_path": "$EXP",
  "partition_json_relative": "partition.json",
  "sumocfg_prefix": "simulation",
  "route_partition_prefix": "test_routes"
}
JSON

        echo "Writing run_mpi.slurm..."
        cat > run_mpi.slurm <<SLURM
#!/bin/bash
#SBATCH --job-name=sumo_metisA_${N}
#SBATCH --output=stdout-%x-%j.out
#SBATCH --error=stderr-%x-%j.err
#SBATCH --time=00:20:00
#SBATCH --nodes=1
#SBATCH --ntasks=$N
#SBATCH --ntasks-per-node=$N
#SBATCH --cpus-per-task=1
#SBATCH --mem=16G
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
export SUMO_HOME="\$SUMO_ROOT/share/sumo"
export PATH="\$SUMO_ROOT/bin:\$PATH"

export GCC13_LIB=/cvmfs/software.eessi.io/versions/2023.06/software/linux/x86_64/amd/zen4/software/GCCcore/13.2.0/lib64
export LD_LIBRARY_PATH="\$GCC13_LIB:\$SUMO_ROOT/lib:\$SUMO_ROOT/lib64:\$EBROOTXERCESMINCPLUSPLUS/lib:\${LD_LIBRARY_PATH:-}"

cd "$EXP"

export OMPI_MCA_pml=ob1
export OMPI_MCA_btl=self,vader,tcp

EXEC=$EXEC
CONFIG=$EXP/mpi_config.json

mpirun -np $N "\$EXEC" "\$CONFIG"
SLURM

        for RUN in "${RUNS[@]}"; do
            RUN_DIR=run$RUN

            if [[ -f "$RUN_DIR/result.json" ]]; then
                echo "$PT_NAME / METIS_A / ${N}-part / $RUN_DIR already has result.json, skipping."
                continue
            fi

            echo "Submitting $PT_NAME / METIS_A / ${N}-part / $RUN_DIR"

            rm -f result.json edgedata_*.xml tripinfo_*.xml stdout-sumo_*.out stderr-sumo_*.err

            if ! sbatch --wait run_mpi.slurm; then
                echo "ERROR: Slurm job failed for $PT_NAME / METIS_A / ${N}-part / $RUN_DIR"
                echo "Check logs in: $EXP"
                exit 1
            fi

            if [[ ! -f result.json ]]; then
                echo "ERROR: result.json was not created for $PT_NAME / METIS_A / ${N}-part / $RUN_DIR"
                echo "Check logs in: $EXP"
                exit 1
            fi

            mkdir -p "$RUN_DIR"

            mv result.json "$RUN_DIR/"
            mv edgedata_*.xml "$RUN_DIR/" 2>/dev/null || true
            mv tripinfo_*.xml "$RUN_DIR/" 2>/dev/null || true

            rm -f stdout-sumo_*.out stderr-sumo_*.err

            echo "Saved successful run to $EXP/$RUN_DIR"
        done
    done
done

echo
echo "All METIS_A partition_map.py experiments finished successfully."