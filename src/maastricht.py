import osmnx as ox

print("starting...")
G = ox.graph_from_place("Maastricht, Netherlands", network_type="drive", simplify=False)
ox.save_graph_xml(G, filepath="maastricht.osm")
print("maastricht.osm saved.")