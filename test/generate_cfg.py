import json
import os
import sumolib

"""
This tool reads parittion.json for the parititon and writes one SUMo config file per parition which was needed for a previous simulaiton corodinator trial and can be reused for future use. 
Written by Lars 
"""


with open('additional_tools/partition.json', 'r') as f:
    data = json.load(f)
    n_partitions = data['nPartitions']

net_file_path = "group-3-hpc-1/LuSTScenario-master/scenario/lust.net.xml"
vtypes_path = "group-3-hpc-1/LuSTScenario-master/scenario/vtypes.add.xml"

os.makedirs("cfg", exist_ok=True)
os.makedirs("results", exist_ok=True)

for i in range(n_partitions):
    routefile = f"/group-3-hpc-1/cfg/partition_{i}.rou.xml"
    
    cfg_content = f'''<configuration>
    <input>
        <net-file value="{net_file_path}"/>
        <route-files value="{routefile}"/>
        <additional-files value="{vtypes_path}"/>
    </input>
    <output>
        <tripinfo-output value="../results/tripinfo_{i}.xml"/>
        <summary-output value="../results/summary_{i}.xml"/>
    </output>
    <time>
        <begin value="0"/>
    </time>
</configuration>'''
    
    with open(f"cfg/part_{i}.sumocfg", "w") as f:
        f.write(cfg_content)
    print(f"file wrote : cfg/part_{i}.sumocfg")
