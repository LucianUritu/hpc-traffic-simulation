# How to use cpp, cmake etc

## Pre-requisites

### Have SUMO installed

To install and build SUMO follow this guide: https://sumo.dlr.de/docs/Developer/index.html#build_instructions

### Path to libsumo
It is possible that you will have to create an env variable DYLD_LIBRARY_PATH. In that case run
```
export DYLD_LIBRARY_PATH=$SUMO_HOME/bin:$DYLD_LIBRARY_PATH
```
This will work if you have SUMO_HOME set. If not, first run (change \<path-to-sumo-main\> to a proper value)
```
export SUMO_HOME=<path-to-sumo-main>
```

### MPI
You need to have OpenMPI installed locally. On mac run
```
brew install open-mpi
```
For some reason I have it instlalled from source, so if this doesnt work with <b>brew</b>, you can also try that way.

## How to compile
### If you added new package
Modify CMakeLists.txt accordingly. Then run in directory mpi_scripts (or where your CMakeLists.txt and script is)
```
cmake . -DCMAKE_CXX_COMPILER=mpicxx
```

### If changed the code
Run in directory mpi_scripts
```
make
```

## How to run
Run in directory mpi_scripts. Change \<N\> to the number of MPI processes you want to spawn.
```
mpirun -np <N> bin/simple_simulation <mpi-config-path>
```

## MPI config file

We use a json config file to pass relevant arguments. It should look something like this

```
{
    "config_root_path" : "test_network_4",
    "partition_json_relative" : "partition.json",
    "sumocfg_prefix" : "simulation",
    "route_partition_prefix" : "test_routes"
}
```

This config files works for files inside **test_network_4**. Each MPI process reads a file **test_network_4/partition.json**, and then each MPI process runs sumo simulation with **test_network_4/simulation_\<mpi-rank\>.sumocfg** config file.

Important considerations:

<li>

<ul>Inside .rou.xml file of each partition there have to be all of the routes (not only those from current partition). This way we can easily transfer vehicles between simulations without overhead of sending route's edges</ul>

<ul>Inside each .sumocfg file **step-length** has to be set to 0.1 or lower, also **end** time has to be set:

```
<time>
    <step-length value="0.1"/>
    <end value="3600">
</time>
```

</ul>

</li>

# Running the MPI experiments on the cluster

This part explains the commands used to run the MPI experiments on the cluster. These commands assume that the project is located here:

```
/data/i6405943/group-3-hpc
```

The experiment folders are stored here:

```
/data/i6405943/group-3-hpc/experiments
```

Each demand model has its own folder:

```
experiments/partition-testing
experiments/partition-testing1
experiments/partition-testing2
experiments/partition-testing3
experiments/partition-testing4
```

Inside each folder, the baseline files are in `baseline`, and the MPI partition experiments are in `MPI`.

## Connecting to the cluster

Connect using ssh:

```
ssh inumber@dacsgpu0001.fse-cslab.nl
```

This opens a shell on the login node of the cluster. From there, jobs can be prepared and submitted to Slurm.

## Setting up the environment on the cluster

Run this after connecting to the cluster:

```
cd /data/i6405943/group-3-hpc

source /cvmfs/software.eessi.io/versions/2023.06/init/bash

module load GCCcore/13.2.0
module load Python/3.11.5-GCCcore-13.2.0
module load OpenMPI/4.1.6-GCC-13.2.0
module load CMake/3.27.6-GCCcore-13.2.0
module load Xerces-C++/3.2.5-GCCcore-13.2.0
module load METIS/5.1.0-GCCcore-13.2.0
module load nlohmann_json/3.11.3-GCCcore-13.2.0

source .venv/bin/activate

export SUMO_ROOT=/data/i6405943/software/sumo-install
export SUMO_HOME="$SUMO_ROOT/share/sumo"
export PATH="$SUMO_ROOT/bin:$PATH"

export GCC13_LIB=/cvmfs/software.eessi.io/versions/2023.06/software/linux/x86_64/amd/zen4/software/GCCcore/13.2.0/lib64
export LD_LIBRARY_PATH="$GCC13_LIB:$SUMO_ROOT/lib:$SUMO_ROOT/lib64:$EBROOTXERCESMINCPLUSPLUS/lib:${LD_LIBRARY_PATH:-}"

export PYTHONPATH="$SUMO_HOME/tools:/data/i6405943/group-3-hpc/additional_tools:/data/i6405943/group-3-hpc/experiments/partition-testing/MPI:${PYTHONPATH:-}"
```

This does the following:

<li>

<ul>loads the EESSI software environment</ul>
<ul>loads Python, OpenMPI, CMake, Xerces-C++, METIS and nlohmann_json</ul>
<ul>activates the Python virtual environment</ul>
<ul>makes the locally installed SUMO version available</ul>
<ul>sets the library path so that libsumo, Xerces and the GCC libraries can be found</ul>
<ul>adds SUMO tools and the project helper scripts to PYTHONPATH</ul>

</li>



## Compiling on the cluster

If the C++ code changed, rebuild the MPI executable:

```
cd /data/i6405943/group-3-hpc/mpi_scripts
make
```

This creates or updates:

```
/data/i6405943/group-3-hpc/mpi_scripts/bin/simple_simulation
```

This is the executable used by the MPI Slurm jobs.

# Running baseline simulations

A baseline simulation is a normal serial SUMO run. It is used as the reference result for the MPI simulations.

## Running one baseline manually

Go to the baseline directory:

```
cd /data/i6405943/group-3-hpc/experiments/partition-testing/baseline
```

Submit the baseline job:

```
sbatch run_baseline.slurm
```

Use this to check if it runs:

```
squeue -u $USER
```

After the run, check the logs:

```
cat stdout-sumo_baseline-*.out
cat stderr-sumo_baseline-*.err
ls -lh
```

If there are no errors and `baseline_result.json` exists, the run worked.

## Saving one baseline run

After checking the logs, move the output into a run folder. Here the example is for run1:

```
mkdir -p run1

mv baseline_result.json run1/
mv tripinfo.xml run1/
mv edgedata.xml run1/

rm -f stdout-sumo_baseline-*.out
rm -f stderr-sumo_baseline-*.err
```

Use the same commands for run2 and run3 by changing the folder name.

## Running the missing baselines automatically

The script `run_missing_baselines.sh` runs baseline runs for the demand model folders that still need them.

First put the script on the cluster from your Mac:

```
scp -O /Users/ivrs/Downloads/run_missing_baselines.sh \
  i6405943@dacsgpu0001.fse-cslab.nl:/data/i6405943/group-3-hpc/
```

Then on the cluster:

```
cd /data/i6405943/group-3-hpc
chmod +x run_missing_baselines.sh
```

Run it in the background:

```
nohup ./run_missing_baselines.sh > missing_baselines.log 2>&1 &
```

Watch progress:

```
tail -f missing_baselines.log
```

`nohup` keeps the script running if the ssh connection closes. The `> missing_baselines.log 2>&1` part writes both normal output and error output to the log file.

# Running partition algorithms manually

The general flow for one MPI partition experiment is:

```
baseline/routes.rou.xml
→ copy files into MPI/<ALGO>/<N>-part/
→ run route extraction
→ run partition_map_algos.py
→ create mpi_config.json
→ submit MPI Slurm job
→ save the results into run1, run2 or run3
```

## 1. Set variables for one experiment

Example: `partition-testing`, algorithm `GRID`, 2 partitions.

Run this on the cluster:

```
cd /data/i6405943/group-3-hpc

PT=/data/i6405943/group-3-hpc/experiments/partition-testing
ALGO_DIR=GRID
ALGO_ARG=grid
N=2
EXP=$PT/MPI/$ALGO_DIR/${N}-part
```

Here:

```
PT       = which demand model folder you are using
ALGO_DIR = folder name
ALGO_ARG = argument passed to partition_map_algos.py
N        = number of partitions
EXP      = final experiment folder
```

For the algorithms use:

```
GRID      -> grid
KD        -> kd
SPECTRAL  -> spectral
LOUVAIN   -> louvain
METIS_B   -> metis
```

`METIS_A` is run separately with `partition_map.py`.

## 2. Create the MPI experiment folder and copy baseline files

```
mkdir -p "$EXP"

cp "$PT/baseline/maastricht_connected.net.xml" "$EXP/"
cp "$PT/baseline/routes.rou.xml" "$EXP/"
cp "$PT/baseline/simulation.sumocfg" "$EXP/"
```

Go into the folder:

```
cd "$EXP"
```

Check:

```
ls
```

You should see:

```
maastricht_connected.net.xml
routes.rou.xml
simulation.sumocfg
```

## 3. Run route extraction for MPI

```
python /data/i6405943/group-3-hpc/additional_tools/routes_extraction.py routes.rou.xml
```

Check:

```
ls test_routes.rou.xml
```

This creates `test_routes.rou.xml`. This file is used by the partitioning scripts and later split into partition-specific route files.

## 4. Overwrite simulation.sumocfg for MPI partitioning

```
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
```

Verify:

```
grep -n "net-file\|route-files" simulation.sumocfg
```

You want:

```
<net-file value="maastricht_connected.net.xml"/>
<route-files value="test_routes.rou.xml"/>
```

The config points SUMO to the network file and the extracted route file.

## 5. Run the partitioning algorithm

```
PYTHONPATH="$PT/MPI:/data/i6405943/group-3-hpc/additional_tools:$SUMO_HOME/tools:$PYTHONPATH" \
python "$PT/MPI/partition_map_algos.py" simulation.sumocfg "$N" "$ALGO_ARG"
```

For the example this becomes:

```
PYTHONPATH="$PT/MPI:/data/i6405943/group-3-hpc/additional_tools:$SUMO_HOME/tools:$PYTHONPATH" \
python "$PT/MPI/partition_map_algos.py" simulation.sumocfg 2 grid
```

Check outputs:

```
ls partition.json simulation_*.sumocfg
ls test_routes_*.rou.xml
```

This creates:

<li>

<ul>`partition.json`, which tells the MPI code which edges are inside, incoming and outgoing for each partition</ul>
<ul>`simulation_0.sumocfg`, `simulation_1.sumocfg`, etc.</ul>
<ul>`test_routes_0.rou.xml`, `test_routes_1.rou.xml`, etc.</ul>

</li>

## 6. Create mpi_config.json

```
cat > mpi_config.json <<JSON
{
  "config_root_path": "$EXP",
  "partition_json_relative": "partition.json",
  "sumocfg_prefix": "simulation",
  "route_partition_prefix": "test_routes"
}
JSON
```

Verify:

```
python -m json.tool mpi_config.json
```

This config tells the C++ MPI program where the partition files are and what filename prefixes should be used.

## 7. Create the MPI Slurm job and submit

```
cat > run_mpi.slurm <<SLURM
#!/bin/bash
#SBATCH --job-name=sumo_${ALGO_ARG}_${N}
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

EXEC=/data/i6405943/group-3-hpc/mpi_scripts/bin/simple_simulation
CONFIG=$EXP/mpi_config.json

mpirun -np $N "\$EXEC" "\$CONFIG"
SLURM
```

Submit:

```
sbatch --wait run_mpi.slurm
```

`sbatch --wait` submits the job and waits until it finishes. This is useful when the command is part of a larger script.

Check:

```
squeue -u $USER
```

After it finishes:

```
cat stdout-sumo_*.out
cat stderr-sumo_*.err
cat result.json
ls -lh
```

If `result.json` exists and contains `runtime`, the run worked.

## 8. Save the MPI run

After checking logs, move the output into a run folder. Here the example is for run1:

```
mkdir -p run1

mv result.json run1/
mv edgedata_*.xml run1/
mv tripinfo_*.xml run1/

rm -f stdout-*.out
rm -f stderr-*.err
```

For run2 and run3, use the same commands but change the folder name.

## Removing files from a failed run

This has to be run in the experiment directory:

```
rm -f result.json edgedata_*.xml tripinfo_*.xml stdout-sumo_*.out stderr-sumo_*.err
```

This removes partial outputs so that the failed run can be submitted again.

# Running METIS_A (1st implementation)

`METIS_A` uses the original `partition_map.py` tool instead of `partition_map_algos.py`.

If the script is on your computer, copy it to the cluster:

```
scp -O /Users/ivrs/Downloads/run_metis_a_partition_map.sh \
  i6405943@dacsgpu0001.fse-cslab.nl:/data/i6405943/group-3-hpc/
```

Then on the cluster:

```
cd /data/i6405943/group-3-hpc
chmod +x run_metis_a_partition_map.sh
```

Run it in the background:

```
nohup ./run_metis_a_partition_map.sh > metis_a_partition_map.log 2>&1 &
```

Watch progress:

```
tail -f metis_a_partition_map.log
```

This script runs METIS_A for each demand model, partition count and run count. It saves the results in:

```
experiments/partition-testing*/MPI/METIS_A/<N>-part/run*
```

# Running the rest of the partition algorithms

The script `run_remaining_partition_algos.sh` runs the other partitioning algorithms for all demand models.

On the cluster:

```
cd /data/i6405943/group-3-hpc
chmod +x run_remaining_partition_algos.sh
```

Run it in the background:

```
nohup ./run_remaining_partition_algos.sh > remaining_partition_algos.log 2>&1 &
```

Watch progress:

```
tail -f remaining_partition_algos.log
```

This script runs the algorithms from `partition_map_algos.py` and saves outputs under:

```
experiments/partition-testing*/MPI/<ALGO>/<N>-part/run*
```

# Running comparisons

The comparison script compares each MPI run to its matching baseline run.

It uses:

```
/data/i6405943/group-3-hpc/additional_tools/Compare_serial_vs_parallel.py
```

This script reads:

<li>

<ul>baseline `tripinfo.xml` and `edgedata.xml`</ul>
<ul>MPI `tripinfo_*.xml` and `edgedata_*.xml`</ul>

</li>

and writes:

```
comparison_tripinfo.csv
comparison_edgedata.csv
comparison.log
```

inside each MPI run folder.

## Running all comparisons

If the script is on your Mac, copy it to the cluster:

```
scp -O /Users/ivrs/Downloads/run_all_comparisons_additional_tools.sh \
  i6405943@dacsgpu0001.fse-cslab.nl:/data/i6405943/group-3-hpc/
```

Then on the cluster:

```
cd /data/i6405943/group-3-hpc
chmod +x run_all_comparisons_additional_tools.sh
nohup ./run_all_comparisons_additional_tools.sh > all_comparisons.log 2>&1 &
```

Watch it:

```
tail -f all_comparisons.log
```

If the comparison script fails because an algorithm folder exists but the runs were not done, either remove that unused algorithm folder or use a comparison wrapper that skips that algorithm.

## Deleting comparison files

If comparisons need to be regenerated, delete the old comparison files:

```
scp -O /Users/ivrs/Downloads/delete_comparison_outputs.sh \
  i6405943@dacsgpu0001.fse-cslab.nl:/data/i6405943/group-3-hpc/
```

Then on the cluster:

```
cd /data/i6405943/group-3-hpc
chmod +x delete_comparison_outputs.sh

./delete_comparison_outputs.sh
```

This deletes:

```
comparison_tripinfo.csv
comparison_edgedata.csv
comparison.log
```

It does not delete the original MPI result files.

# Collecting results for git

The script `collect_results_for_git.sh` copies the files needed for the report into one folder.

It copies from MPI runs:

```
comparison_tripinfo.csv
comparison_edgedata.csv
comparison.log
result.json
```

It copies from baseline runs:

```
baseline_result.json
```

It does not copy baseline `tripinfo.xml` or `edgedata.xml`.

## Creating the results archive on the cluster

If the script is on your Mac, copy it to the cluster:

```
scp -O /Users/ivrs/Downloads/collect_results_for_git.sh \
  i6405943@dacsgpu0001.fse-cslab.nl:/data/i6405943/group-3-hpc/
```

Then on the cluster:

```
cd /data/i6405943/group-3-hpc
chmod +x collect_results_for_git.sh
./collect_results_for_git.sh
```

This creates:

```
/data/i6405943/group-3-hpc/results_for_git
/data/i6405943/group-3-hpc/results_for_git.tar.gz
```

## Downloading the results to your computer

Run this from your computer terminal, not from inside ssh:

```
scp -O i6405943@dacsgpu0001.fse-cslab.nl:/data/i6405943/group-3-hpc/results_for_git.tar.gz \
  /Users/ivrs/group-3-hpc/
```

Then unpack it locally:

```
cd /Users/ivrs/group-3-hpc
tar -xzf results_for_git.tar.gz
```

You should now have:

```
/Users/ivrs/group-3-hpc/results_for_git
```

Commit it with:

```
git add results_for_git
git commit -m "Add simulation result comparisons"
git push
```

If `git pull` complains about divergent branches, use:

```
git pull --rebase origin main
git push origin main
```

# Useful commands

Check running jobs:

```
squeue -u $USER
```

Watch a log file:

```
tail -f <log-file>
```

Stop watching a log file:

```
Ctrl + C
```

Cancel a Slurm job:

```
scancel <JOBID>
```

Check files in a folder:

```
ls -lh
```

Check a json file:

```
python -m json.tool <file>.json
```

Clear MPI logs in the current folder:

```
rm -f stdout-*.out stderr-*.err
```
