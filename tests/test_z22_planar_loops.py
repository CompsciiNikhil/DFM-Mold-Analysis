from collections import defaultdict

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_VERTEX
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRep import BRep_Tool

from geometry.topology import build_topology_maps


STEP_FILE = "data/Part3.stp"

Z_TARGET = 22.0
Z_TOLERANCE = 1e-6


def get_edge_vertices(edge, vertex_map):

    explorer = TopExp_Explorer(
        edge,
        TopAbs_VERTEX,
    )

    vertices = []

    while explorer.More():

        vertex = explorer.Current()

        vertex_id = vertex_map.FindIndex(vertex)

        if vertex_id > 0:
            vertices.append(vertex_id)

        explorer.Next()

    return list(dict.fromkeys(vertices))


def get_point(vertex_map, vertex_id):

    vertex = vertex_map.FindKey(vertex_id)

    point = BRep_Tool.Pnt(vertex)

    return (
        point.X(),
        point.Y(),
        point.Z(),
    )


def is_z22_edge(edge, vertex_map):

    vertices = get_edge_vertices(
        edge,
        vertex_map,
    )

    if len(vertices) != 2:
        return False

    for vertex_id in vertices:

        _, _, z = get_point(
            vertex_map,
            vertex_id,
        )

        if abs(z - Z_TARGET) > Z_TOLERANCE:
            return False

    return True


def polygon_area(points):

    """
    Shoelace area in XY.
    """

    if len(points) < 3:
        return 0.0

    area = 0.0

    for i in range(len(points)):

        x1, y1, _ = points[i]

        x2, y2, _ = points[
            (i + 1) % len(points)
        ]

        area += (
            x1 * y2
            - x2 * y1
        )

    return abs(area) * 0.5


def canonical_cycle(cycle):

    cycle = list(cycle)

    variants = []

    n = len(cycle)

    for i in range(n):

        variants.append(
            tuple(
                cycle[i:] +
                cycle[:i]
            )
        )

    reverse_cycle = list(
        reversed(cycle)
    )

    for i in range(n):

        variants.append(
            tuple(
                reverse_cycle[i:] +
                reverse_cycle[:i]
            )
        )

    return min(variants)


def find_cycles(
    graph,
    max_depth=20,
):

    found = set()

    vertices = sorted(graph.keys())

    def dfs(
        start,
        current,
        path_vertices,
        path_edges,
    ):

        if len(path_edges) > max_depth:
            return

        for neighbor, edge_id in graph.get(
            current,
            [],
        ):

            if neighbor == start:

                if len(path_edges) >= 3:

                    found.add(
                        canonical_cycle(
                            path_edges
                        )
                    )

                continue

            if neighbor in path_vertices:
                continue

            if neighbor < start:
                continue

            dfs(
                start,
                neighbor,
                path_vertices | {neighbor},
                path_edges + [edge_id],
            )

    for start in vertices:

        dfs(
            start,
            start,
            {start},
            [],
        )

    return sorted(
        found,
        key=lambda x: (
            len(x),
            x,
        ),
    )


def order_cycle_vertices(
    cycle,
    edge_vertices,
):

    """
    Convert an unordered cycle edge list
    into ordered vertex points.
    """

    edge_map = {}

    for edge_id in cycle:

        v1, v2 = edge_vertices[
            edge_id
        ]

        edge_map.setdefault(
            v1,
            []
        ).append(
            (v2, edge_id)
        )

        edge_map.setdefault(
            v2,
            []
        ).append(
            (v1, edge_id)
        )

    start = min(edge_map.keys())

    ordered_vertices = [
        start
    ]

    current = start
    previous_edge = None

    while True:

        options = [
            item
            for item in edge_map[current]
            if item[1] != previous_edge
        ]

        if not options:
            break

        next_vertex, edge_id = options[0]

        if next_vertex == start:

            break

        ordered_vertices.append(
            next_vertex
        )

        current = next_vertex
        previous_edge = edge_id

        if len(
            ordered_vertices
        ) > len(cycle):

            break

    return ordered_vertices


def main():

    # =========================================================
    # LOAD STEP
    # =========================================================

    reader = STEPControl_Reader()

    if reader.ReadFile(
        STEP_FILE
    ) != IFSelect_RetDone:

        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    shape = reader.OneShape()

    # =========================================================
    # CANONICAL TOPOLOGY
    # =========================================================

    (
        _,
        edge_map,
        vertex_map,
    ) = build_topology_maps(
        shape
    )

    # =========================================================
    # COLLECT Z=22 EDGES
    # =========================================================

    z22_edges = []

    edge_vertices = {}

    for edge_id in range(
        1,
        edge_map.Size() + 1,
    ):

        edge = edge_map.FindKey(
            edge_id
        )

        if not is_z22_edge(
            edge,
            vertex_map,
        ):

            continue

        vertices = get_edge_vertices(
            edge,
            vertex_map,
        )

        z22_edges.append(edge_id)

        edge_vertices[
            edge_id
        ] = vertices

    # =========================================================
    # GRAPH
    # =========================================================

    graph = defaultdict(list)

    for edge_id in z22_edges:

        v1, v2 = edge_vertices[
            edge_id
        ]

        graph[v1].append(
            (v2, edge_id)
        )

        graph[v2].append(
            (v1, edge_id)
        )

    # =========================================================
    # CYCLES
    # =========================================================

    cycles = find_cycles(
        graph,
        max_depth=20,
    )

    # =========================================================
    # MEASURE CYCLES
    # =========================================================

    results = []

    for cycle in cycles:

        ordered_vertices = (
            order_cycle_vertices(
                cycle,
                edge_vertices,
            )
        )

        points = [
            get_point(
                vertex_map,
                vertex_id,
            )
            for vertex_id in ordered_vertices
        ]

        if len(points) < 3:
            continue

        area = polygon_area(points)

        results.append(
            {
                "edges": cycle,
                "vertices": ordered_vertices,
                "area": area,
            }
        )

    results.sort(
        key=lambda x: x["area"],
        reverse=True,
    )

    # =========================================================
    # OUTPUT
    # =========================================================

    print(
        "\nZ=22 PLANAR LOOP ANALYSIS"
    )

    print(
        "-------------------------"
    )

    print(
        f"Z=22 edges : "
        f"{len(z22_edges)}"
    )

    print(
        f"Cycles     : "
        f"{len(results)}"
    )

    print(
        "\nLargest loops by XY area:"
    )

    for index, result in enumerate(
        results[:10],
        start=1,
    ):

        print(
            f"\n{index}. "
            f"Area = "
            f"{result['area']:.6f}"
        )

        print(
            f"   Edges = "
            f"{len(result['edges'])}"
        )

        print(
            f"   IDs   = "
            f"{result['edges']}"
        )

        print(
            f"   Vertices = "
            f"{result['vertices']}"
        )


if __name__ == "__main__":
    main()