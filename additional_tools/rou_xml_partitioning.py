from lxml import etree
from partition_map import PartitionMapEdges, PartitionInfo, EdgeInfo, IncomingEdgeInfo, OutgoingEdgeInfo
from copy import deepcopy

'''
    Authored by Antoni
'''


'''
    routeElement is one of:
        - route
        - flow
        - trip
        - vehicle 
'''

'''
    Given dictionary of edge_id_map_partition, create partition_map_routes dictionary for each route in given file
    
    edge_id_map_partition is a dict, with:
        - edgeID as keys
        - partitionIdx as values
        
    partition_map_routes is a dict with:
        - partitionIdx as keys
        - list[routeElement] as values
        
    The function has to iterate over every route element in the xml file, for each route:
        - Based on edge_id_map_partition, the partitionIdx of the first edge in the route is decided.
        - Then the parent of this element is added to the list of this partition
    
    Possible cases:
        - route is in the root of the file (will have id)
        - route is nested inside a vehicle (no id, but we have to manage the vehicle correctly)
        
    Additional considerations:
        - also create a route_map_partition: route -> partitionIdx
        - route can be added directly to partition_map_routes
        - after moving routes, go over flows, use route
        - flows:
            -
'''

'''
    Group each route with proper partition. If it is a standalone route, the route is added to the proper partitons list,
    if it is a nested route, the parent of the route is added to the proper partition
'''
def create_partition_map_routes(rou_xml_path : str, edge_id_map_partition : dict, n_partitions : int) -> list:
    tree = etree.parse(rou_xml_path)
    root = tree.getroot()

    partition_map_routes_as_xml_element = {i : [] for i in range(n_partitions)}
    already_filtered = set()
    routes = root.findall(".//route")
    route_ID_map_partition = {}
    for route in routes:
        start_edge_ID = route.attrib["edges"].split()[0]
        # print(start_edge_ID)
        partitionIdx = edge_id_map_partition[start_edge_ID]
        if "id" in route.attrib:
            route_ID_map_partition[route.attrib["id"]] = partitionIdx
        if route.getparent().tag != "routes" and route.getparent().tag != "route-alternatives":
            partition_map_routes_as_xml_element[partitionIdx].append(route.getparent())
            already_filtered.add(route.getparent())
        else:
            for partition_tree in partition_map_routes_as_xml_element.values():
                partition_tree.append(route)
            # partition_map_routes_as_xml_element[partitionIdx].append(route)
            already_filtered.add(route)
    
    flows = root.findall(".//flow")
    for flow in flows:
        if flow in already_filtered: continue
        partitionIdx = -1
        if "route" in flow.attrib:
            partitionIdx = route_ID_map_partition[flow.attrib["route"]]
        elif "from" in flow.attrib:
            partitionIdx = edge_id_map_partition[flow.attrib["from"]]
        if partitionIdx != -1: partition_map_routes_as_xml_element[partitionIdx].append(flow)
    
    trips = root.findall(".//trips")
    for trip in trips:
        if trip in already_filtered: continue
        if "from" in trip.attrib:
            partitionIdx = edge_id_map_partition[trip.attrib["from"]]
            partition_map_routes_as_xml_element[partitionIdx].append(trip)
        
    vehicles = root.findall(".//vehicle")
    for vehicle in vehicles:
        if vehicle in already_filtered: continue
        if "route" in vehicle.attrib:
            partitionIdx = route_ID_map_partition[vehicle.attrib["route"]]
            partition_map_routes_as_xml_element[partitionIdx].append(vehicle)
            
    partition_xml_trees = [etree.ElementTree(etree.Element("routes")) for _ in range(n_partitions)]
    for i, tree in enumerate(partition_xml_trees):
        root = tree.getroot()
        for route_element in partition_map_routes_as_xml_element[i]:
            copied = deepcopy(route_element)
            root.append(copied)
    return partition_xml_trees
    
    

def generate_rou_xml_partition(rou_xml_path : str,edge_id_map_partition : dict, n_partitions : int):
    partition_xml_trees = create_partition_map_routes(rou_xml_path, edge_id_map_partition, n_partitions)
    return partition_xml_trees