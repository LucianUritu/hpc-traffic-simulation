from lxml import etree
from copy import deepcopy
from fastnanoid import generate
import sys

'''
    Authored by Antoni
'''

'''
    extract_routes_from_vehicles : String -> ETree
    Purpouse: extracts route xml elements nested within vehicles to allow more efficient MPI communication
    How it is done:
        - xml tree is loaded
        - new xml tree is created 
        - we iterate over each vehicle element in a tree,
            * if it is referencing route by id, it is left as it is and copied to new xml tree
            * if route is nested inside vehicle tag, the nesteed route is copied and saved to new xml tree (as not nested).
            random id with size < 15 bytes is generated and assigned to newly created route. Reference to this route is
            then added to the vehicle description, and vehicle is then copied to new xml tree.
        - new xml tree is saved 
'''
 
def generate_route_id():
    generated = generate(size=15)
    return generated
    
def extract_routes_from_vehicles(rou_xml_path : str) -> etree:
    org_tree = etree.parse(rou_xml_path)
    org_root = org_tree.getroot()
    
    new_root = etree.Element("routes")
    ref = 0
    noref = 0
    vehicles = org_root.findall(".//vehicle")
    max_veh_id_len = 0
    for vehicle in vehicles:
        max_veh_id_len = max(max_veh_id_len, len(vehicle.get("id")))
        if "route" in vehicle.attrib:
            ref+=1
            vehicle_copy = deepcopy(vehicle)
            new_root.append(vehicle_copy)
        else:
            for child in vehicle:
                if child.tag == "route": 
                    noref+=1
                    vehicle.remove(child)
                    vehicle_copy = etree.Element("vehicle")
                    vehicle_copy.attrib.update(deepcopy(vehicle.attrib))
                    child_copy = etree.Element("route")
                    child_copy.set("edges", child.get("edges"))
                    # deepcopy(child)
                    
                    
                    route_id = str(generate_route_id())
                    vehicle_copy.set("route", route_id)
                    child_copy.set("id", route_id)
                    new_root.append(child_copy)
                    new_root.append(vehicle_copy)
                    break
    print(f"Found {ref} vehicles with referenced, {noref} with no referneced route")
    print(f"Max length of vehicle id is {max_veh_id_len}")
    new_tree = etree.ElementTree(new_root)
    return new_tree
    
def overwrite_xml_file_with_route_extraction(path : str):
    tree = extract_routes_from_vehicles(path)
    tree.write("test_routes.rou.xml", pretty_print=True)

if __name__ == "__main__":
    if len(sys.argv) < 2 : print("Usage: python3 routes_extraction.py <routes-xml-file-path>")
    path = sys.argv[1]
    tree = extract_routes_from_vehicles(path)
    tree.write("test_routes.rou.xml", pretty_print=True)
    
