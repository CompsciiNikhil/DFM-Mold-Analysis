import os
import sys
from collections import defaultdict

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_VERTEX
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRep import BRep_Tool

from geometry.topology import build_topology_maps


STEP_FILE = "data/Part3.stp"

Z_TOLERANCE = 1e-5


def get_edge_vertices(edge, vertex_map):

    explorer = TopExp_Explorer(
        edge,
        TopAbs_VERTEX,
    )

    vertices = []

    while explorer.More():

        vertex = explorer.Current()

        vertex_id = vertex_map.FindIndex(
            vertex
        )

        if vertex_id > 0:
            vertices.append(vertex_id)

        explorer.Next()

    return list(
        dict.fromkeys(vertices)
    )


def get_point(vertex_map, vertex_id):

    vertex = vertex_map.FindKey(
        vertex_id
    )

    p = BRep_Tool.Pnt(vertex)

    return (
        p.X(),
        p.Y(),
        p.Z(),
    )


def collect_z_levels(vertex_map):

    levels = []

    for vertex_id in range(
        1,
        vertex_map.Size() + 1,
    ):

        _, _, z = get_point(
            vertex_map,
            vertex_id,
        )

        levels.append(z)

    levels.sort()

    clusters = []

    current = [
        levels[0]
    ]

    for z in levels[1:]:

        if abs(
            z - current[-1]
        ) <= Z_TOLERANCE:

            current.append(z)

        else:

            clusters.append(current)

            current = [z]

    clusters.append(current)

    return [
        sum(c) / len(c)
        for c in clusters
    ]


def edges_at_z(
    edge_map,
    vertex_map,
    z,
):

    result = []

    for edge_id in range(
        1,
        edge_map.Size() + 1,
    ):

        edge = edge_map.FindKey(
            edge_id
        )

        vertices = get_edge_vertices(
            edge,
            vertex_map,
        )

        if len(vertices) != 2:
            continue

        valid = True

        for vertex_id in vertices:

            _, _, vz = get_point(
                vertex_map,
                vertex_id,
            )

            if abs(
                vz - z
            ) > Z_TOLERANCE:

                valid = False
                break

        if valid:

            result.append(
                edge_id
            )

    return result


def build_graph(
    edge_ids,
    edge_map,
    vertex_map,
):

    graph = defaultdict(list)

    edge_vertices = {}

    for edge_id in edge_ids:

        edge = edge_map.FindKey(
            edge_id
        )

        vertices = get_edge_vertices(
            edge,
            vertex_map,
        )

        if len(vertices) != 2:
            continue

        v1, v2 = vertices

        edge_vertices[
            edge_id
        ] = (
            v1,
            v2,
        )

        graph[v1].append(
            (
                v2,
                edge_id,
            )
        )

        graph[v2].append(
            (
                v1,
                edge_id,
            )
        )

    return graph, edge_vertices


def canonical_cycle(edge_ids):

    edge_ids = list(edge_ids)

    variants = []

    n = len(edge_ids)

    for i in range(n):

        variants.append(
            tuple(
                edge_ids[i:]
                + edge_ids[:i]
            )
        )

    reversed_edges = list(
        reversed(edge_ids)
    )

    for i in range(n):

        variants.append(
            tuple(
                reversed_edges[i:]
                + reversed_edges[:i]
            )
        )

    return min(variants)


def find_cycles(graph):

    cycles = set()

    vertices = sorted(
        graph.keys()
    )

    def dfs(
        start,
        current,
        visited_vertices,
        path_edges,
    ):

        for neighbor, edge_id in graph[
            current
        ]:

            if neighbor == start:

                if len(path_edges) >= 3:

                    cycles.add(
                        canonical_cycle(
                            path_edges
                        )
                    )

                continue

            if neighbor in visited_vertices:
                continue

            if neighbor < start:
                continue

            dfs(
                start,
                neighbor,
                visited_vertices | {
                    neighbor
                },
                path_edges + [
                    edge_id
                ],
            )

    for start in vertices:

        dfs(
            start,
            start,
            {start},
            [],
        )

    return list(cycles)


def order_cycle_vertices(
    cycle,
    edge_vertices,
):

    adjacency = defaultdict(list)

    for edge_id in cycle:

        v1, v2 = edge_vertices[
            edge_id
        ]

        adjacency[v1].append(
            (
                v2,
                edge_id,
            )
        )

        adjacency[v2].append(
            (
                v1,
                edge_id,
            )
        )

    start = min(
        adjacency.keys()
    )

    ordered = [
        start
    ]

    current = start
    previous_edge = None

    while True:

        choices = [
            item
            for item in adjacency[
                current
            ]
            if item[1] != previous_edge
        ]

        if not choices:
            break

        next_vertex, edge_id = choices[0]

        if next_vertex == start:
            break

        ordered.append(
            next_vertex
        )

        current = next_vertex
        previous_edge = edge_id

        if len(ordered) > len(cycle):

            break

    return ordered


def calculate_area(
    cycle,
    edge_vertices,
    vertex_map,
):

    vertices = order_cycle_vertices(
        cycle,
        edge_vertices,
    )

    if len(vertices) < 3:
        return 0.0

    points = [
        get_point(
            vertex_map,
            vertex_id,
        )
        for vertex_id in vertices
    ]

    area = 0.0

    for i in range(
        len(points)
    ):

        x1, y1, _ = points[i]

        x2, y2, _ = points[
            (i + 1) % len(points)
        ]

        area += (
            x1 * y2
            - x2 * y1
        )

    return abs(area) * 0.5


def analyze_plane(
    z,
    edge_map,
    vertex_map,
):

    edge_ids = edges_at_z(
        edge_map,
        vertex_map,
        z,
    )

    if not edge_ids:

        return None

    graph, edge_vertices = build_graph(
        edge_ids,
        edge_map,
        vertex_map,
    )

    cycles = find_cycles(
        graph
    )

    cycle_data = []

    for cycle in cycles:

        area = calculate_area(
            cycle,
            edge_vertices,
            vertex_map,
        )

        cycle_data.append(
            {
                "edges": len(cycle),
                "area": area,
                "ids": cycle,
            }
        )

    cycle_data.sort(
        key=lambda item:
            item["area"],
        reverse=True,
    )

    return {
        "z": z,
        "edges": len(edge_ids),
        "cycles": len(cycles),
        "largest_area":
            (
                cycle_data[0]["area"]
                if cycle_data
                else 0.0
            ),
        "largest_edges":
            (
                cycle_data[0]["edges"]
                if cycle_data
                else 0
            ),
        "cycle_data": cycle_data,
    }


def main():

    reader = STEPControl_Reader()

    if reader.ReadFile(
        STEP_FILE
    ) != IFSelect_RetDone:

        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    shape = reader.OneShape()

    (
        _,
        edge_map,
        vertex_map,
    ) = build_topology_maps(
        shape
    )

    levels = collect_z_levels(
        vertex_map
    )

    results = []

    for z in levels:

        result = analyze_plane(
            z,
            edge_map,
            vertex_map,
        )

        if result is not None:

            results.append(result)

    # ---------------------------------------------------------
    # Rank by largest enclosed planar area
    # ---------------------------------------------------------

    results.sort(
        key=lambda item:
            item["largest_area"],
        reverse=True,
    )

    print(
        "\nPLANE LOOP RANKING"
    )

    print(
        "------------------"
    )

    print(
        " Z        Edges   Cycles   "
        "Largest Area   Loop Edges"
    )

    print(
        "---------------------------------------------"
    )

    for result in results:

        print(
            f"{result['z']:7.3f}   "
            f"{result['edges']:5d}   "
            f"{result['cycles']:6d}   "
            f"{result['largest_area']:12.6f}   "
            f"{result['largest_edges']:10d}"
        )

    # ---------------------------------------------------------
    # Detailed top candidates
    # ---------------------------------------------------------

    print(
        "\nTOP PLANAR LOOP CANDIDATES"
    )

    print(
        "--------------------------"
    )

    for i, result in enumerate(
        results[:10],
        start=1,
    ):

        print(
            f"\n{i}. Z = "
            f"{result['z']:.6f}"
        )

        print(
            f"   Edges       : "
            f"{result['edges']}"
        )

        print(
            f"   Cycles      : "
            f"{result['cycles']}"
        )

        print(
            f"   Largest area: "
            f"{result['largest_area']:.6f}"
        )

        print(
            f"   Loop edges  : "
            f"{result['largest_edges']}"
        )

        if result["cycle_data"]:

            print(
                "   Top cycles:"
            )

            for cycle in result[
                "cycle_data"
            ][:3]:

                print(
                    f"     "
                    f"Area={cycle['area']:.6f}, "
                    f"Edges={cycle['edges']}"
                )


if __name__ == "__main__":
    main()