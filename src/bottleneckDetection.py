import xml.etree.ElementTree as ET
import pandas as pd

def parse_osm_file(traffic_file):
    tree = ET.parse(traffic_file)
    root = tree.getroot()

    edges = []
    for interval in root.findall('interval'):
        for edge in interval.findall('edge'):
            edges.append({
                'edge_id': edge.get('id', ''),
                'speed': float(edge.get('speed') or 0),
                'density': float(edge.get('density') or 0),
                'occupancy': float(edge.get('occupancy') or 0),
                'sampledSeconds': float(edge.get('sampledSeconds') or 0),
                'waitingTime': float(edge.get('waitingTime') or 0),
                'timeLoss': float(edge.get('timeLoss') or 0),
            })

    if not edges:
        return None
    return pd.DataFrame(edges)

def get_congestion(df):
    max_density = df['density'].max() or 1
    max_occupancy = df['occupancy'].max() or 1
    max_speed = df['speed'].max() or 1
    max_waiting = df['waitingTime'].max() or 1 

    df['norm_density'] = df['density'] / max_density
    df['norm_occupancy'] = df['occupancy'] / max_occupancy
    df['norm_speed'] = df['speed'] / max_speed
    df['norm_waiting'] = df['waitingTime'] / max_waiting  
    df['inv_speed'] = 1 - df['norm_speed']

    df['congestion_score'] = (
        0.3 * df['norm_density'] +
        0.2 * df['norm_occupancy'] +
        0.3 * df['inv_speed'] +      
        0.2 * df['norm_waiting']
    )
    return df
    
def detect_bottlenecks(edgedata, n=5):
    df = parse_osm_file(edgedata)

    if df is None or df.empty:
        print("No edge data parsed.")
        return None

    df = df[df['sampledSeconds'] > 0]  

    df = get_congestion(df)
    bottlenecks = df.nlargest(n, 'congestion_score')

    print('Top 5 Bottlenecks')
    for rank, (_, row) in enumerate(bottlenecks.iterrows(), 1):
        print(f"\nRank {rank}: Edge {row['edge_id']}")
        print(f"  Congestion Score: {row['congestion_score']:.4f}")
        print(f"  Avg Speed: {row['speed']:.2f} m/s")
        print(f"  Density: {row['density']:.2f} veh/km")
        print(f"  Occupancy: {row['occupancy']:.2f}%")
        print(f"  Waiting Time: {row['waitingTime']:.2f} s")
        print(f"  Time Loss: {row['timeLoss']:.2f} s")

    df.sort_values('congestion_score', ascending=False).to_csv('congestion_results.csv', index=False)
    return bottlenecks  

if __name__ == '__main__':
    bottlenecks = detect_bottlenecks('src/edgedata.xml', n=5)