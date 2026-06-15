"""
generate_maastricht_bus_routes.py — Build SUMO bus routes from real Maastricht line data.

Algorithm:
  1. Geocode each named stop via the Nominatim OSM API.
  2. Convert WGS84 → UTM zone 31N, then apply the SUMO network offset to get SUMO XY coordinates.
  3. Parse all network edges and find the nearest edge midpoint for each stop.
  4. For each line, chain stops in order using a greedy shortest-hop path through the edge graph (BFS on edge connectivity).
  5. Output one <route> + <flow> per line, ready for scale_flows.py.
  
Usage:
    python generate_maastricht_bus_routes.py 
        -n maastricht_connected.net.xml 
        -o maastricht_bus_routes.rou.xml

    # Preview without writing:
    python generate_maastricht_bus_routes.py -n maastricht_connected.net.xml --dry-run
"""

import argparse
import math
import time
import xml.etree.ElementTree as ET
from collections import defaultdict, deque

import requests
from pyproj import Transformer

#Actual Maastricht bus lines: ([line_number],[line_name],[Intermidiate-Stops])
MAASTRICHT_LINES = [
    (1,  "Malberg – De Heeg", ["Malberg", "Wilhelminasingel Maastricht", "Station Maastricht", "MUMC Maastricht", "De Heeg Maastricht"]),

    (2,  "Oud Caberg – De Heeg", ["Oud Caberg Maastricht", "Wilhelminasingel Maastricht", "Station Maastricht", "Scharn Maastricht", "Heer Maastricht", "De Heeg Maastricht"]),

    (3,  "Wolder – P+R Noord", ["Wolder Maastricht", "Wilhelminasingel Maastricht", "Station Maastricht", "Nazareth Maastricht", "Maastricht Noord"]),

    (4,  "Valkenburg – Caberg", ["Valkenburg aan de Geul", "Scharn Maastricht", "Station Maastricht", "Wilhelminasingel Maastricht", "Pottenberg Maastricht", "Caberg Maastricht"]),

    (5,  "Daalhof – Heugem", ["Daalhof Maastricht", "Wilhelminasingel Maastricht", "Station Maastricht", "MUMC Maastricht", "Heugem Maastricht"]),

    (6,  "Daalhof – Amby", ["Daalhof Maastricht", "Wilhelminasingel Maastricht", "Station Maastricht", "De Geusselt Maastricht", "Amby Maastricht"]),

    (7,  "Forum MECC – loop", ["Forum MECC Maastricht", "Heer Maastricht", "Caberg Maastricht", "Pottenberg Maastricht", "Wilhelminasingel Maastricht", "Heer Maastricht", "Forum MECC Maastricht"]),

    (8,  "Boschpoort – Valkenburg", ["Boschpoort Maastricht", "Bemelen", "Valkenburg aan de Geul"]),

    (9,  "Station – Bunde loop", ["Station Maastricht", "Céramique Maastricht", "Tongerseplein Maastricht", "Emmaplein Maastricht", "Wilhelminasingel Maastricht", "Limmel Maastricht", "Borgharen", "Itteren", "Bunde"]),

    (10, "P+R Noord – Heer", ["Maastricht Noord", "Wilhelminasingel Maastricht", "Randwyck Maastricht", "Heer Maastricht"]),

    (11, "Station loop", ["Station Maastricht", "Mosae Forum Maastricht", "Emmaplein Maastricht", "Tongerseplein Maastricht", "Céramique Maastricht", "Station Maastricht"]),

    (12, "Boschpoort – Villapark",["Boschpoort Maastricht", "Wilhelminasingel Maastricht", "Villapark Maastricht"]),

    (15, "Station – Eijsden",["Station Maastricht", "Wilhelminasingel Maastricht", "Heugemerveld Maastricht", "Daalhof Maastricht", "Eijsden"]),

    (48, "Station – Kanne", ["Station Maastricht", "Wilhelminasingel Maastricht", "Mariaberg Maastricht", "Kanne, Riemst"]),
]

# Hardcoded coordinate overrides for stops that Nominatim geocodes incorrectly
# or that land on disconnected parts of the road network.
# Format: "stop name" -> (lat, lon)
STOP_OVERRIDES = {
    # Wilhelminasingel is the main ring road buses use around the city centre.
    # Nominatim returns the pedestrian Vrijthof area which is a network dead end.
    "Wilhelminasingel Maastricht": (50.8488, 5.6985),
    # Kanne is a small Belgian village — Nominatim cannot find it by name.
    "Kanne, Riemst": (50.7553, 5.6720),
    # Malberg is a residential area with no nearby driveable roads in the OSM extract.
    "Malberg": (50.8580, 5.6620),
    # Wolder is on the network boundary — use a nearby connected road.
    "Wolder Maastricht": (50.8380, 5.6620),
}


def geocode_stop(name,session,cache):
    """written by: David Jimenez Lorenzo. 
    returns (lat,lon) for a given stop name using Nominatim
    returns None on failure"""
    
    #check if the stop was already looked up
    if name in cache:
        return cache[name]

    # Use hardcoded override if available (bypasses Nominatim for problem stops)
    if name in STOP_OVERRIDES:
        lat, lon = STOP_OVERRIDES[name]
        cache[name] = (lat, lon)
        print(f"'{name}': {lat:.5f}, {lon:.5f}  [hardcoded]")
        return (lat, lon)
    
    #building the request for the Nominatim API
    params = {
        "q": f"{name}, Netherlands",
        "format": "json",
        "limit": 1,
        "countrycodes": "nl,be",
    }
    
    try:
        resp = session.get("https://nominatim.openstreetmap.org/search",
                           params=params,
                           headers={"User-Agent":"maastricht-sumo-bus-route-generator/1.0"},
                           timeout=10,
                        )
        resp.raise_for_status()
        results = resp.json()
        
        #if we go a non-empty response, we extract the first (best) match
        if results:
            lat = float(results[0]["lat"])
            lon = float(results[0]["lon"])  # FIX: was results[0]["lat"]
            cache[name] = (lat, lon)
            print(f"'{name}': {lat:.5f}, {lon:.5f}")
            time.sleep(1.1) #Nomitami enforces a max of 1 req/s
            return (lat, lon)
        else:
            print(f"{name}, was not found")
            cache[name] = None
            return None
    except Exception as exc:
        print(f"'{name}' - error geocoding: {exc}")
        cache[name] = None
        return None
            
            
def make_converter(proj_param, net_offset_x, net_offset_y):
    """
    written by: David Jimenez Lorenzo
    returns a function latlon_to_sumo(lat,lon) -> (x,y)
    using the projection and offset from the SUMO <location> tag
    we try to map the real world lat-lon of a stop to the 
    x,y coordinates of out sumo simulation using the location tag that
    SUMO provides
    """
    
    #sets up a pyproj transformer from the WGS84 
    #(EPSG:4326 is the standard code for lat/lon) to 
    # UTM zone 31N(what SUMO uses).
    transformer = Transformer.from_crs("EPSG:4326", proj_param, always_xy=True)
    
    def convert(lat,lon):
        utm_x, utm_y = transformer.transform(lon, lat)
        sumo_x = utm_x + net_offset_x
        sumo_y = utm_y + net_offset_y
        return sumo_x, sumo_y
    
    return convert

def parse_location(net_file):
    """
    written by: David Jimenez Lorenzo
    extract the projParameter and netOffset from the SUMO network 
    <location tag>
    """
    
    tree = ET.parse(net_file)
    root = tree.getroot()
    loc = root.find("location")
    if loc is None:
        raise ValueError("NO LOCATION TAG")
    
    offset_str = loc.get("netOffset", "0,0").split(",")
    offset_x = float(offset_str[0])
    offset_y = float(offset_str[1])
    proj_param = loc.get("projParameter", "+proj=utm +zone=31 +ellps=WGS84 +datum=WGS84 +units=m +no_defs")
    
    return offset_x, offset_y, proj_param

def parse_network(net_file):
    """
    written by: David Jimenez Lorenzo
    Returns:
        edges      : {edge_id -> {"from": node, "to": node, "mx": float, "my": float}}
        node_out   : {node_id -> [edge_ids leaving that node]}
    algorithm: planned by AI. 
    """
    tree = ET.parse(net_file)
    root = tree.getroot()
    edges    = {}
    node_out = defaultdict(list)

    for edge in root.findall("edge"):
        eid = edge.get("id", "")
        if eid.startswith(":"):
            #skip internals
            continue
        frm = edge.get("from")
        to  = edge.get("to")
        if not frm or not to:
            continue

        # Compute midpoint from lane shape (first lane) or fall back to nodes
        lane = edge.find("lane")
        mx = None
        my = None
        if lane is not None:
            shape = lane.get("shape", "")
            pts   = [tuple(map(float, p.split(","))) for p in shape.split() if "," in p]
            if pts:
                mx = sum(p[0] for p in pts) / len(pts)
                my = sum(p[1] for p in pts) / len(pts)

        edges[eid]    = {"from": frm, "to": to, "mx": mx, "my": my}
        node_out[frm].append(eid)

    print(f"Network: {len(edges)} edges loaded.")
    return edges, node_out

def nearest_edge(sumo_x, sumo_y, edges, allowed=None):
    """
    written by: David Jimenez Lorenzo
    Return the edge_id whose midpoint is closest to (sumo_x, sumo_y).
    Now that we have the stops mapped to x y on the sumo map, we want to actually
    map these to an actual edge on the simulation and not have them floating in the map
    we do this by simply checking distance to edge's middlepoints.
    If allowed is provided, only consider edges in that set (e.g. main component).
    """
    best_id   = None
    best_dist = float("inf")

    candidates = allowed if allowed is not None else edges.keys()
    for eid in candidates:
        data = edges.get(eid)
        if data is None: continue
        mx = data["mx"]
        my = data["my"]
        if mx is None:
            continue
        distance = math.hypot(sumo_x - mx, sumo_y - my)
        if distance < best_dist:
            best_dist = distance
            best_id   = eid

    return best_id, best_dist

def reverse_edge(eid):
    """
    Return the opposite-direction edge ID for a SUMO edge.
    SUMO represents bidirectional roads as two edges: 'edgeID' and '-edgeID'.
    e.g.  '7126882'    -> '-7126882'
          '-7128970#1' -> '7128970#1'
    """
    return eid[1:] if eid.startswith("-") else f"-{eid}"

def bfs_path(from_edge, to_edge, edges, node_out):
    """
    Written by: david jimenez lroenzo
    
    we want to find how to physically get through the network from one stop to the other
    we will simply do BFS for this
    
    returns a list of edge IDs, or none if unreachable 
    """
    
    #in case the stops got mapped to the same edge
    if from_edge == to_edge:
        return [from_edge]

    # Queue: (current_edge, path_so_far)
    queue   = deque([(from_edge, [from_edge])])
    visited = {from_edge}

    while queue:
        current, path = queue.popleft()
        next_node = edges[current]["to"]
        for neighbour in node_out.get(next_node, []):
            if neighbour in visited:
                continue
            new_path = path + [neighbour]
            if neighbour == to_edge:
                return new_path
            visited.add(neighbour)
            queue.append((neighbour, new_path))

    return None

def bfs_path_with_fallback(from_edge, to_edge, edges, node_out):
    """
    Try BFS with the original edges first, then retry with reversed versions
    of from_edge and/or to_edge if the direct attempt fails.

    One-way edges in SUMO mean a stop can snap to an edge whose 'to' node
    points away from the rest of the network. Trying the reverse edge
    (opposite direction on the same road) often resolves this.

    Tries four combinations:
        (from,     to)
        (from_rev, to)
        (from,     to_rev)
        (from_rev, to_rev)
    Returns the first successful path, or None if all fail.
    """
    from_rev = reverse_edge(from_edge)
    to_rev   = reverse_edge(to_edge)

    candidates = [
        (from_edge, to_edge),
        (from_rev,  to_edge),
        (from_edge, to_rev),
        (from_rev,  to_rev),
    ]

    for f, t in candidates:
        if f not in edges or t not in edges:
            continue
        path = bfs_path(f, t, edges, node_out)
        if path is not None:
            if f != from_edge:
                print(f"      (used reversed from-edge: {f})")
            if t != to_edge:
                print(f"      (used reversed to-edge: {t})")
            return path

    return None

def build_line_route(stop_edges, edges, node_out, line_num):
    """
    written by: David Jimenez Lorenzo
    
    Chain BFS paths between consecutive stop edges.
    Returns a flat list of edge IDs with no duplicates at join points.
    """
    full_route = []
    for i in range(len(stop_edges) - 1):
        seg = bfs_path_with_fallback(stop_edges[i], stop_edges[i + 1], edges, node_out)
        if seg is None:
            print(f"LINE {line_num}, no path found between {stop_edges[i]} and {stop_edges[i+1]} — segment skipped.")
            continue
        if full_route:
            # Avoid duplicating the junction edge
            seg = seg[1:]
        full_route.extend(seg)

    return full_route


def write_routes(lines_data, output_file, sim_begin, sim_end, bus_period, bus_type):
    """
    blame: David Jimenez Lorenzo
    this function aims to collect all the routes created and write them out as a SUMO readable
    XML file.
    DISCLAIMER: this function has been written by AI, it seems like it was mostly just formatting and 
    documentation reading therefore I left it up to AI. 
    """
    
    root = ET.Element("routes")
    root.set("xmlns:xsi", "http://www.w3.org/2001/XMLSchema-instance")
    root.set("xsi:noNamespaceSchemaLocation",
             "http://sumo.dlr.de/xsd/routes_file.xsd")

    for line_num, line_name, corridor in lines_data:
        route_id  = f"bus_lijn_{line_num}"
        flow_id   = f"flow_lijn_{line_num}"
        line_ref  = f"{line_num}:0"
        edges_str = " ".join(corridor)

        route_elem = ET.Element("route", id=route_id, edges=edges_str)
        flow_elem  = ET.Element(
            "flow",
            id=flow_id,
            type=bus_type,
            route=route_id,
            begin=str(sim_begin),
            end=str(sim_end),
            period=str(bus_period),
            line=line_ref,
        )
        ET.SubElement(flow_elem, "param", key="name", value=line_name)
        root.append(route_elem)
        root.append(flow_elem)

    ET.indent(root, space="    ")
    ET.ElementTree(root).write(output_file, encoding="unicode", xml_declaration=True)
    print(f"\nRoutes written to '{output_file}'.")
    print(f"Next:  python scale_flows.py -i {output_file} -o maastricht_bus_scaled.rou.xml -s 2.0")
    
    
def generate(net_file, output_file, sim_begin, sim_end, bus_period, bus_type, dry_run):
    """
    blame: David Jimenez Lorenzo
    Putting everything together.
    DISCLAIMER: some printing statements are for debugging purposes and AI wrote them in order to help me spot bugs, I left them in
    since they seemed appropiate information 
    """

    # Parse network projection
    print("Reading network projection...")
    offset_x, offset_y, proj_param = parse_location(net_file)
    print(f"netOffset= ({offset_x}, {offset_y})  proj={proj_param}")
    latlon_to_sumo = make_converter(proj_param, offset_x, offset_y)

    # Parse network topology
    print("Parsing network edges...")
    edges, node_out = parse_network(net_file)

    # Find the main strongly connected component by BFS from every edge,
    # keeping the largest reachable set. Snapping stops to edges outside
    # the main component causes BFS routing to fail entirely.
    print("Finding main connected component...")
    checked = set()
    components = []
    for eid in edges:
        if eid not in checked:
            comp = set()
            queue = deque([eid])
            comp.add(eid)
            while queue:
                cur = queue.popleft()
                for nb in node_out.get(edges[cur]["to"], []):
                    if nb not in comp:
                        comp.add(nb)
                        queue.append(nb)
            components.append(comp)
            checked |= comp
    main_component = max(components, key=len)
    print(f"Main component: {len(main_component)} / {len(edges)} edges")

    # Geocode all unique stop names
    seen = set()
    for _, _, stops in MAASTRICHT_LINES:
        for s in stops:
            seen.add(s)
    unique_stops = list(seen)
    length_unique_stops = len(unique_stops)
    print(f"Geocoding {length_unique_stops} unique stops via Nominatim...")
    geocache = {}
    session  = requests.Session()
    for stop in unique_stops:
        geocode_stop(stop, session, geocache)

    # Snap each stop to nearest network edge
    print("Snapping stops to network edges...")
    stop_to_edge = {}
    for stop, latlon in geocache.items():
        if latlon is None:
            stop_to_edge[stop] = None
            continue
        lat, lon = latlon
        sx, sy   = latlon_to_sumo(lat, lon)
        eid, dist = nearest_edge(sx, sy, edges, allowed=main_component)
        stop_to_edge[stop] = eid
        print(f"{stop}  edge {eid}  (dist={dist:.1f}m)")

    # Build route for each line
    print("Building line routes...")
    lines_data = []
    for line_num, line_name, stops in MAASTRICHT_LINES:
        print(f"Line {line_num}: {line_name}")
        stop_edges = []
        for stop in stops:
            eid = stop_to_edge.get(stop)
            if eid is None:
                print(f"Skipping stop: {stop}, could not be geocoded or snapped.")
            else:
                stop_edges.append(eid)

        if len(stop_edges) < 2:
            print(f"Skipping line... fewer than 2 stops.")
            continue

        corridor = build_line_route(stop_edges, edges, node_out, line_num)
        if not corridor:
            print(f"Skipping line... no connected route could be built.")
            continue

        print(f"Number of edges:{len(corridor)} for starting stop: {corridor[0]} and ending stop: {corridor[-1]}")
        lines_data.append((line_num, line_name, corridor))

    print(f"{len(lines_data)} / {len(MAASTRICHT_LINES)} lines successfully built.")

    if dry_run:
        print("Dry run, no file written.")
        return

    write_routes(lines_data, output_file, sim_begin, sim_end, bus_period, bus_type)

def main():
    parser = argparse.ArgumentParser(
        description="Generate SUMO bus routes for Maastricht from real line data."
    )
    parser.add_argument("-n", "--network",required=True, help="SUMO network file (.net.xml)")
    parser.add_argument("-o", "--output",default="maastricht_bus_routes.rou.xml", help="Output routes file (default: maastricht_bus_routes.rou.xml)")
    parser.add_argument("--begin",type=int, default=0, help="Simulation begin time in seconds (default: 0)")
    parser.add_argument("--end",type=int, default=3600, help="Simulation end time in seconds (default: 3600)")
    parser.add_argument("--bus-period", type=int, default=600, help="Bus headway in seconds (default: 600 = every 10 min)")
    parser.add_argument("--bus-type", default="bus", help="SUMO vehicle type ID (default: 'bus')")
    parser.add_argument("--dry-run", action="store_true", help="Run pipeline and print results without writing output.")
    args = parser.parse_args()

    generate(
        net_file   = args.network,
        output_file= args.output,
        sim_begin  = args.begin,
        sim_end    = args.end,
        bus_period = args.bus_period,
        bus_type   = args.bus_type,
        dry_run    = args.dry_run,
    )

if __name__ == "__main__":
    main()
