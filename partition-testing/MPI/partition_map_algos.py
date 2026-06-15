"""
written by Ivars using Anteks partition_map.py code. used to be able to run the sparial partitioning algorithms provided by partitioners.py
"""

from partitioners import NetworkContext, ALGORITHMS, compute_metrics
import sumolib
import pathlib
import sys
from copy import deepcopy
import pprint
import subprocess
from dataclasses import dataclass, asdict, field
import json
from lxml import etree

'''
    General idea is:
    - we read sumo network file
    - network file is converted into format readable by METIS
    - METIS is run and partitions the network
    - we go Go through incoming edges of each vertex
        IF the other vertex of the edge is not in the same partition:
            - put it to incoming in this partition
            - put it to outgoing in the other partition
        ELSE put it to inside of this partition
    - partition of edges is saved into a json file
'''

ORIGINAL_GRAPH_FILE_NAME = "network.graph"
    
@dataclass
class EdgeInfo:
    edgeID : str

@dataclass
class IncomingEdgeInfo(EdgeInfo):
    fromPartitionIdx : int
    
@dataclass
class OutgoingEdgeInfo(EdgeInfo):
    toPartitionIdx : int
    
@dataclass
class PartitionInfo:
    partitionIndex : int
    insideEdges : list[EdgeInfo] = field(default_factory=lambda: [])
    incomingEdges : list[IncomingEdgeInfo] = field(default_factory=lambda: [])
    outgoingEdges : list[OutgoingEdgeInfo] = field(default_factory=lambda: [])
    
@dataclass
class PartitionMapEdges:
    nPartitions : int
    partitionInfoList : list[PartitionInfo] = field(default_factory=lambda: [])
    
    def __post_init__(self):
        for i in range(self.nPartitions):
            self.partitionInfoList.append(PartitionInfo(i))
    
    def addEdgeToPartion(self, edgeInfo : EdgeInfo, partitionIdx : int):
        partitionInfo = self.partitionInfoList[partitionIdx]
        match edgeInfo:
            case IncomingEdgeInfo():
                partitionInfo.incomingEdges.append(edgeInfo)
                return
            case OutgoingEdgeInfo():
                partitionInfo.outgoingEdges.append(edgeInfo)
                return
            case _:
                partitionInfo.insideEdges.append(edgeInfo)
                return
   
   
def rou_xml_partition(parent_dir : pathlib.Path, rou_xml_path : str, edge_id_map_partition : dict, n_partitinos : int):
    from rou_xml_partitioning import generate_rou_xml_partition 
    rou_xml_path_resolved = parent_dir / rou_xml_path
    partition_rou_xml_trees = generate_rou_xml_partition(str(rou_xml_path_resolved), edge_id_map_partition, n_partitinos)
    
    name_splited = rou_xml_path.split("/")[-1].split(".", 1)
    base_name = name_splited[0]
    format_name = name_splited[1]
    names = []
    for i, tree in enumerate(partition_rou_xml_trees):
        names.append(f"{base_name}_{i}.{format_name}")
        tree.write(f"{base_name}_{i}.{format_name}", pretty_print = True)
        # print(f"{base_name}_{i}.{format_name}")
    return names

def get_network_path(main_cfg_path : str):
    tree = etree.parse(main_cfg_path)
    root = tree.getroot()
    netfile = root.findall(".//net-file")[0].attrib["value"]
    return pathlib.Path(main_cfg_path).parent / netfile
    

'''
    Given a sumo cfg file, generate a new cfg file for each partitiion.
    Also generate any needed xml file (mostly about .rou.xml)
    This involves:
        - reading main cfg file
        - going over <route-files> (.rou.xml) files and generating new trees
        - traversing over main cfg file and copying it for each partrition, with modified file names for:
            * <route-files>
            * <output-files>
            
'''
def generate_partition_xmls_and_cfgs(main_cfg_path : str, n_partitions : int, edge_id_map_partition : dict):
    tree = etree.parse(main_cfg_path)
    root = tree.getroot()
    xml_paths = root.find(".//route-files").attrib["value"].split(",")
    partition_trees = [deepcopy(tree) for _ in range(n_partitions)]
    route_files = [[] for _ in range(n_partitions)]
    parent_dir = pathlib.Path(main_cfg_path).parent
    for xml_path in xml_paths:
        values = rou_xml_partition(parent_dir,xml_path, edge_id_map_partition, n_partitions)
        for i, v in enumerate(values):
            route_files[i].append(v) 
    for i, p_tree in enumerate(partition_trees):
        p_root = p_tree.getroot()
        p_root.find(".//route-files").attrib["value"] = ','.join(route_files[i])
        out = p_root.findall(".//output/*")
        for el in out:
            old = el.attrib["value"]
            name_splited = old.split(".", 1)
            base_name = name_splited[0]
            format_name = name_splited[1]
            el.attrib["value"] = f"{base_name}_{i}.{format_name}"
        # print(etree.tostring(p_tree, pretty_print = True))
        cfg_name_splited = main_cfg_path.split("/")[-1].split(".", 1)
        cfg_base_name = cfg_name_splited[0]
        cfg_format_name = cfg_name_splited[1]
        p_tree.write(f"{cfg_base_name}_{i}.{cfg_format_name}", pretty_print = True)
        
    
'''
    Generates proper network partition : sumocfg, rou.xml and partition.json files
    Created files are stored in directory where it was run
    Provide a <path-to-sumo-cfg> that contains fields for network, trips etc.
'''
def main():
    if len(sys.argv) < 4: 
        print(f"Usage: {sys.argv[0]} <path-to-sumo-cfg> <n-partitions> <algorithm>")
        print(f"Algorithms: {', '.join(ALGORITHMS.keys())}")
        return

    SUMO_CFG = sys.argv[1] 
    N_PARTITIONS = int(sys.argv[2])
    ALGORITHM = sys.argv[3]

    if ALGORITHM not in ALGORITHMS:
        raise ValueError(f"Unknown algorithm {ALGORITHM}. Choose from: {list(ALGORITHMS.keys())}")

    if N_PARTITIONS <= 1:
        print(f"Numbet of partitions should be greater than 1!")
        return
    PARTITION_GRAPH_FILE_NAME = ORIGINAL_GRAPH_FILE_NAME+f".part.{N_PARTITIONS}"
    
    # Path to network file / map is extracted from .sumocfg file
    MAP_PATH = get_network_path(SUMO_CFG)
    print(MAP_PATH)
    net = sumolib.net.readNet(MAP_PATH)
    nodes = list(net.getNodes())
    node_index = {node.getID() : i + 1 for i, node in enumerate(nodes)}

    partition_map_vertices_idx = {}
    for i in range(N_PARTITIONS):
        partition_map_vertices_idx[i] = []

    vertices_idx_map_partition = {}
    edge_id_map_partition = {}
        
    partition_map_edges = PartitionMapEdges(N_PARTITIONS)

    adjacency = {i + 1: [] for i in range(len(nodes))}

    edge_count = 0

    for node in nodes:
        src_index = node_index[node.getID()]
        for edge in node.getOutgoing():
            toID = edge.getToNode().getID()
            toIndex = node_index[toID]
            edgeName = edge.getName()
            
            # For now we will be using weight 1 for each edge
            adjacency[src_index].append((toIndex, edgeName, 1))
            if not net.getEdge(edge.getID()).getBidi():
                adjacency[toIndex].append((src_index, edgeName, 1))
            
    edge_count = sum(len(v) for v in adjacency.values()) // 2

    with(open(ORIGINAL_GRAPH_FILE_NAME, "w")) as f:
        f.write(f"{len(nodes)} {edge_count} 011\n")
        for nID, nIndex in node_index.items():
            adj_data = " ".join(f"{adjIndex} {weigth}" for adjIndex, edgeName, weigth in adjacency[nIndex])
            f.write(f"1 {adj_data}\n")
            
    coords = {
    node_index[node.getID()]: node.getCoord()
    for node in nodes
    }

    ctx = NetworkContext(
    nodes=[node.getID() for node in nodes],
    node_index=node_index,
    adjacency=adjacency,
    coords=coords,
    graph_file=ORIGINAL_GRAPH_FILE_NAME
    )

    assignment = ALGORITHMS[ALGORITHM](ctx, N_PARTITIONS)

    metrics = compute_metrics(ctx, assignment, N_PARTITIONS)
    print(f"Finished {ALGORITHM}")
    print(json.dumps(metrics, indent=4))

    for nodeIdx in range(1, len(nodes) + 1):
        partitionIdx = assignment[nodeIdx]
        partition_map_vertices_idx[partitionIdx].append(nodeIdx)
        vertices_idx_map_partition[nodeIdx] = partitionIdx
        
    for k,v in partition_map_vertices_idx.items():
        print(f"Partition no. {k} has {len(v)} elements")
        
    for node in nodes:
        currentNodeIdx = node_index[node.getID()]
        currentNodePartitionIdx = vertices_idx_map_partition[currentNodeIdx]
        for edge in node.getIncoming():
            fromID = edge.getFromNode().getID()
            fromIdx = node_index[fromID]
            fromPartitionIdx = vertices_idx_map_partition[fromIdx]
            edge_id_map_partition[edge.getID()] = currentNodePartitionIdx
            if currentNodePartitionIdx != fromPartitionIdx:
                partition_map_edges.addEdgeToPartion(IncomingEdgeInfo(edge.getID(), fromPartitionIdx = fromPartitionIdx), currentNodePartitionIdx)
                partition_map_edges.addEdgeToPartion(OutgoingEdgeInfo(edge.getID(), toPartitionIdx=currentNodePartitionIdx), fromPartitionIdx)
            else:
                partition_map_edges.addEdgeToPartion(EdgeInfo(edge.getID()), currentNodePartitionIdx)
                
    # print(json.dumps(asdict(partition_map_edges), indent = 4))

    with open("partition.json", "w") as f:
        json.dump(asdict(partition_map_edges), f, indent = 4)
    
    # partition_rou_xml_trees = rou_xml_partition(ROU_XML_PATH, edge_id_map_partition,  N_PARTITIONS)
    
    # for i, tree in enumerate(partition_rou_xml_trees):
    #     tree.write(f"partition_{i}.rou.xml", pretty_print = True)
    generate_partition_xmls_and_cfgs(SUMO_CFG, N_PARTITIONS, edge_id_map_partition)
    

if __name__ == "__main__":
    main()