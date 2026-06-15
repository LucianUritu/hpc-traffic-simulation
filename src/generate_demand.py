"""
Takes the baseline routes_rou.xl and produces a randomized variant by changing departure time and sampling a random vehicle subset

Usage:
    python generate_demand.py <seed> <output_path>
"""

import xml.etree.ElementTree as ET
import random
import sys
import os
import copy

#Change to your path if necessary 
baseline_path = "/Users/ivrs/group-3-hpc/src/routes.rou.xml"

vehicle_count = 18000
vehicle_std_frac = 0.2
depart_jitter = 180.0

depart_min = 0.0
depart_max = 3598.0
speed_factor_mean = 1.005
speed_factor_std = 0.099
speed_factor_min = 0.75
speed_facator_max = 1.25

def generate(seed: int, output_path: str) -> None:
    rng = random.Random(seed)
    
    #Parse baseline
    tree = ET.parse(baseline_path)
    root = tree.getroot()
    all_vehicles = root.findall("vehicle")

    #Sample vehicle count around a gaussian func
    n_vehicles = int(rng.gauss(vehicle_count, vehicle_std_frac*vehicle_count))
    n_vehicles = max(500, min(n_vehicles, len(all_vehicles)))
    
    #sample without replacement
    sampled = rng.sample(all_vehicles, n_vehicles)
    
    # Build new root (AI generated) 
    new_root = ET.Element("routes")
    new_root.set("xmlns:xsi", "http://www.w3.org/2001/XMLSchema-instance")
    new_root.set("xsi:noNamespaceSchemaLocation","http://sumo.dlr.de/xsd/routes_file.xsd")

    vehicles_with_depart = []
    for v in sampled:
        new_v = copy.deepcopy(v)
        
        #change departure time
        orig_depart = float(new_v.get("depart", 0.0))
        jitter = rng.gauss(0.0, depart_jitter)
        new_depart = orig_depart + jitter
        new_depart = max(depart_min, min(depart_max, new_depart))
        new_v.set("depart", f"{new_depart:.2f}")
        
        #change speed
        sf = rng.gauss(speed_factor_mean, speed_factor_std)
        sf = max(speed_factor_min, min(speed_facator_max, sf))
        new_v.set("speedFactor", f"{sf:.3f}")
        
        vehicles_with_depart.append((new_depart, new_v))
    
    #sumo likes stuff sorted by depart time
    vehicles_with_depart.sort(key=lambda x: x[0])
    
    #reassing id
    for i, (_, new_v) in enumerate(vehicles_with_depart):
        new_v.set("id", str(i))
        new_root.append(new_v)
        
    # Write output (ai gen)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    ET.ElementTree(new_root).write(output_path, encoding="unicode", xml_declaration=True)
    
    
if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python generate_demand.py <seed> <output_path>")
        sys.exit(1)
    seed = int(sys.argv[1])
    output_path = sys.argv[2]
    generate(seed, output_path)
    print(f"seed={seed} -> {output_path}")