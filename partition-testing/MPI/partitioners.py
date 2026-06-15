import math
import random as _random
import subprocess
from dataclasses import dataclass, field

"""
This class defines all the partitioning algorithms used in the report and a data call with interchangeabel algorithm whcih makes it easier to switch 
The code also hodl compute_emtrics to get informaiton abotu how good the parititon was.

The six partition algorithms incldue:
    - metis which uses gpmetis for k-way partion whihc minimizes edge-cut to balance partitions
    - grid which uses only the node with the write x y coordinates as the refernce point
    - kd bisects the largest group along its largets axis
    - spectral bisects the largest group using the fiedler vector
    - louvain. which detects communitities iwht the modularity algorithm
more information can eb foudn in the report

Written by Lars and Ivars
"""


@dataclass
class NetworkContext:
    nodes: list                            
    node_index: dict                       
    adjacency: dict                         
    coords: dict                            
    graph_file: str = "network.graph"       

    @property
    def n_nodes(self) -> int:
        return len(self.nodes)

    @property
    def indices(self) -> list:
        return list(self.node_index.values())

    def undirected_adjacency(self) -> dict:
        # make graph with no weights
        adj = {i: set() for i in self.node_index.values()}
        for i, neighbours in self.adjacency.items():
            for j, _name, _w in neighbours:
                adj[i].add(j)
                adj[j].add(i)
        return adj

    def write_metis_graph(self) -> int:
        edge_count = sum(len(v) for v in self.adjacency.values()) // 2
        with open(self.graph_file, "w") as f:
            f.write(f"{self.n_nodes} {edge_count} 011\n")
            for _nID, nIndex in self.node_index.items():
                adj_data = " ".join(
                    f"{adjIndex} {weight}"
                    for adjIndex, _edgeName, weight in self.adjacency[nIndex]
                )
                f.write(f"1 {adj_data}\n")
        return edge_count


# Algorithms
def partition_metis(ctx: NetworkContext, n_partitions: int) -> dict:
    # gpmetis kway partitioning
    ctx.write_metis_graph()
    subprocess.run(["gpmetis", str(ctx.graph_file), str(n_partitions)], check=True)

    part_file = f"{ctx.graph_file}.part.{n_partitions}"
    assignment = {}
    with open(part_file, "r") as f:
        for node_idx, line in enumerate(f, start=1):
            assignment[node_idx] = int(line.strip())
    return assignment


def partition_random(ctx: NetworkContext, n_partitions: int) -> dict:
    # random partitioning
    rng = _random.Random(42)
    indices = ctx.indices
    rng.shuffle(indices)
    return {idx: i % n_partitions for i, idx in enumerate(indices)}


def partition_grid(ctx: NetworkContext, n_partitions: int) -> dict:
    # grid partitioning
    rows, cols = _grid_shape(n_partitions)
    xs = [c[0] for c in ctx.coords.values()]
    ys = [c[1] for c in ctx.coords.values()]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    span_x = (max_x - min_x) or 1.0
    span_y = (max_y - min_y) or 1.0

    assignment = {}
    for idx, (x, y) in ctx.coords.items():
        col = min(cols - 1, int((x - min_x) / span_x * cols))
        row = min(rows - 1, int((y - min_y) / span_y * rows))
        assignment[idx] = (row * cols + col) % n_partitions
    return assignment


def partition_kd(ctx: NetworkContext, n_partitions: int) -> dict:
    #kd partitioning
    groups = [list(ctx.coords.keys())]
    while len(groups) < n_partitions:
        groups.sort(key=len)
        biggest = groups.pop()
        left, right = _coordinate_bisect(biggest, ctx.coords)
        groups.append(left)
        groups.append(right)

    assignment = {}
    for part_idx, group in enumerate(groups):
        for idx in group:
            assignment[idx] = part_idx
    return assignment


def partition_spectral(ctx: NetworkContext, n_partitions: int) -> dict:
    # spectral partitioning
    try:
        import numpy as np
    except ImportError as exc:  # pragma: no cover - depends on env
        raise RuntimeError(
            "the 'spectral' algorithm requires numpy (and optionally scipy)"
        ) from exc

    adj = ctx.undirected_adjacency()
    groups = [list(ctx.node_index.values())]
    while len(groups) < n_partitions:
        groups.sort(key=len)
        biggest = groups.pop()
        if len(biggest) <= 1:
            groups.append(biggest)
            break
        left, right = _spectral_bisect(biggest, adj, np)
        groups.append(left)
        groups.append(right)

    assignment = {}
    for part_idx, group in enumerate(groups):
        for idx in group:
            assignment[idx] = part_idx
    return assignment


def partition_louvain(ctx: NetworkContext, n_partitions: int) -> dict:
    # louvain partitioning
    try:
        import networkx as nx
    except ImportError as exc:  # pragma: no cover - depends on env
        raise RuntimeError(
            "the 'louvain' algorithm requires networkx"
        ) from exc

    adj = ctx.undirected_adjacency()
    G = nx.Graph()
    G.add_nodes_from(ctx.node_index.values())
    for i, neighbours in adj.items():
        for j in neighbours:
            if i < j:
                G.add_edge(i, j)

    communities = _louvain_communities(G, nx)

    communities.sort(key=len, reverse=True)
    bins = [[] for _ in range(n_partitions)]
    sizes = [0] * n_partitions
    for comm in communities:
        target = sizes.index(min(sizes))
        bins[target].extend(comm)
        sizes[target] += len(comm)

    assignment = {}
    for part_idx, group in enumerate(bins):
        for idx in group:
            assignment[idx] = part_idx
    return assignment




def _grid_shape(n: int) -> tuple:
    cols = int(math.ceil(math.sqrt(n)))
    rows = int(math.ceil(n / cols))
    return rows, cols


def _coordinate_bisect(group: list, coords: dict) -> tuple:
    xs = [coords[i][0] for i in group]
    ys = [coords[i][1] for i in group]
    span_x = max(xs) - min(xs)
    span_y = max(ys) - min(ys)
    axis = 0 if span_x >= span_y else 1
    ordered = sorted(group, key=lambda i: coords[i][axis])
    mid = len(ordered) // 2
    return ordered[:mid], ordered[mid:]


def _spectral_bisect(group: list, adj: dict, np) -> tuple:
    local = {node: k for k, node in enumerate(group)}
    m = len(group)
    laplacian = np.zeros((m, m), dtype=float)
    for node in group:
        degree = 0
        for nb in adj[node]:
            if nb in local:
                laplacian[local[node], local[nb]] = -1.0
                degree += 1
        laplacian[local[node], local[node]] = degree

    fiedler = _fiedler_vector(laplacian, np)
    order = sorted(range(m), key=lambda k: fiedler[k])
    mid = m // 2
    left = [group[k] for k in order[:mid]]
    right = [group[k] for k in order[mid:]]
    return left, right


def _fiedler_vector(laplacian, np):
    m = laplacian.shape[0]
    if m > 2:
        try:
            from scipy.sparse import csr_matrix
            from scipy.sparse.linalg import eigsh
            vals, vecs = eigsh(csr_matrix(laplacian), k=2, which="SM")
            order = np.argsort(vals)
            return vecs[:, order[1]]
        except Exception:
            pass
    vals, vecs = np.linalg.eigh(laplacian)
    order = np.argsort(vals)
    return vecs[:, order[1]] if m > 1 else vecs[:, 0]


def _louvain_communities(G, nx) -> list:
    if hasattr(nx, "community") and hasattr(nx.community, "louvain_communities"):
        return [set(c) for c in nx.community.louvain_communities(G, seed=42)]
    try:
        import community as community_louvain  # python-louvain
    except ImportError as exc:
        raise RuntimeError(
            "Louvain needs networkx>=3 (louvain_communities) or python-louvain"
        ) from exc
    partition = community_louvain.best_partition(G, random_state=42)
    groups = {}
    for node, comm in partition.items():
        groups.setdefault(comm, set()).add(node)
    return list(groups.values())



def compute_metrics(ctx: NetworkContext, assignment: dict, n_partitions: int) -> dict:
    adj = ctx.undirected_adjacency()
    edge_cut = 0
    total_edges = 0
    for i, neighbours in adj.items():
        for j in neighbours:
            if i < j:
                total_edges += 1
                if assignment[i] != assignment[j]:
                    edge_cut += 1

    sizes = [0] * n_partitions
    for part in assignment.values():
        sizes[part] += 1
    mean = (sum(sizes) / n_partitions) if n_partitions else 0
    balance = (max(sizes) / mean) if mean else 0.0

    return {
        "edge_cut": edge_cut,
        "total_edges": total_edges,
        "cut_ratio": (edge_cut / total_edges) if total_edges else 0.0,
        "partition_sizes": sizes,
        "balance": balance,
    }


ALGORITHMS = {
    "metis": partition_metis,
    "random": partition_random,
    "grid": partition_grid,
    "kd": partition_kd,
    "spectral": partition_spectral,
    "louvain": partition_louvain,
}