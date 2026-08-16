import os
import sys
from collections import defaultdict

# Add project root to Python import path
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
from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeWire

from geometry.topology import build_topology_maps


STEP_FILE = "data/Part3.stp"

Z_TARGET = 22.0
Z_TOLERANCE = 1e-6


def get_edge_vertices(edge, vertex_map):
    """Return canonical vertex IDs of an edge."""

    explorer = TopExp_Explorer(
        edge,
        TopAbs_VERTEX,
    )

    vertex_ids = []

    while explorer.More():

        vertex = explorer.Current()

        vertex_id = vertex_map.FindIndex(
            vertex
        )

        if vertex_id > 0:
            vertex_ids.append(vertex_id)

        explorer.Next()

    return list(dict.fromkeys(vertex_ids))


def get_point(vertex_map, vertex_id):
    """Return XYZ coordinates of a vertex."""

    vertex = vertex_map.FindKey(
        vertex_id
    )

    point = BRep_Tool.Pnt(vertex)

    return (
        point.X(),
        point.Y(),
        point.Z(),
    )


def is_z22_edge(edge, vertex_map):
    """
    Check whether both endpoints lie on Z=22.
    """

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


def build_planar_graph(
    z22_edges,
    edge_vertices,
):
    """
    Build vertex -> edge adjacency.
    """

    graph = defaultdict(list)

    for edge_id in z22_edges:

        vertices = edge_vertices[
            edge_id
        ]

        if len(vertices) != 2:
            continue

        v1, v2 = vertices

        graph[v1].append(
            (v2, edge_id)
        )

        graph[v2].append(
            (v1, edge_id)
        )

    return graph


def canonical_cycle(edge_ids):
    """
    Normalize a cycle so the same cycle traversed
    from a different starting edge or direction is
    treated as the same cycle.
    """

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


def order_cycle_vertices(
    cycle,
    edge_vertices,
):
    """
    Order vertices around a cycle.
    """

    local_graph = defaultdict(list)

    for edge_id in cycle:

        v1, v2 = edge_vertices[
            edge_id
        ]

        local_graph[v1].append(
            (v2, edge_id)
        )

        local_graph[v2].append(
            (v1, edge_id)
        )

    start_vertex = min(
        local_graph.keys()
    )

    ordered_vertices = [
        start_vertex
    ]

    current_vertex = start_vertex
    previous_edge = None

    while True:

        choices = [
            item
            for item in local_graph[
                current_vertex
            ]
            if item[1] != previous_edge
        ]

        if not choices:
            break

        next_vertex, edge_id = choices[0]

        if next_vertex == start_vertex:
            break

        ordered_vertices.append(
            next_vertex
        )

        current_vertex = next_vertex
        previous_edge = edge_id

        if len(
            ordered_vertices
        ) > len(cycle):

            break

    return ordered_vertices


def calculate_cycle_area(
    cycle,
    edge_vertices,
    vertex_map,
):
    """
    Calculate the XY projected area of a cycle.
    """

    ordered_vertices = order_cycle_vertices(
        cycle,
        edge_vertices,
    )

    if len(ordered_vertices) < 3:
        return 0.0

    points = [
        get_point(
            vertex_map,
            vertex_id,
        )
        for vertex_id in ordered_vertices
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


def find_all_cycles(
    graph,
    edge_vertices,
):
    """
    Find simple cycles in the planar graph.
    """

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

        for neighbor, edge_id in graph.get(
            current,
            [],
        ):

            # Close cycle
            if neighbor == start:

                if len(path_edges) >= 3:

                    cycles.add(
                        canonical_cycle(
                            path_edges
                        )
                    )

                continue

            # Do not revisit a vertex
            if neighbor in visited_vertices:
                continue

            # Avoid duplicate searches
            if neighbor < start:
                continue

            if len(path_edges) >= len(
                edge_vertices
            ):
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


def find_largest_cycle(
    graph,
    edge_vertices,
    vertex_map,
):
    """
    Find the closed cycle with the largest
    projected XY area.
    """

    cycles = find_all_cycles(
        graph,
        edge_vertices,
    )

    if not cycles:
        return None, 0.0

    ranked = []

    for cycle in cycles:

        area = calculate_cycle_area(
            cycle,
            edge_vertices,
            vertex_map,
        )

        ranked.append(
            (
                area,
                cycle,
            )
        )

    ranked.sort(
        key=lambda item: item[0],
        reverse=True,
    )

    return ranked[0][1], ranked[0][0]


def order_cycle_edges(
    cycle,
    edge_vertices,
):
    """
    Convert the selected cycle into an ordered
    edge sequence.
    """

    vertex_to_edges = defaultdict(
        list
    )

    for edge_id in cycle:

        v1, v2 = edge_vertices[
            edge_id
        ]

        vertex_to_edges[v1].append(
            (v2, edge_id)
        )

        vertex_to_edges[v2].append(
            (v1, edge_id)
        )

    start_vertex = min(
        vertex_to_edges.keys()
    )

    ordered_edges = []

    current_vertex = start_vertex
    previous_edge = None

    while True:

        choices = [
            item
            for item in vertex_to_edges[
                current_vertex
            ]
            if item[1] != previous_edge
        ]

        if not choices:
            break

        next_vertex, edge_id = choices[0]

        ordered_edges.append(
            edge_id
        )

        previous_edge = edge_id
        current_vertex = next_vertex

        if current_vertex == start_vertex:
            break

        if len(
            ordered_edges
        ) > len(cycle):

            break

    return ordered_edges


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
        face_map,
        edge_map,
        vertex_map,
    ) = build_topology_maps(
        shape
    )

    # =========================================================
    # FIND ALL Z=22 EDGES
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

        z22_edges.append(
            edge_id
        )

        edge_vertices[
            edge_id
        ] = vertices

    print(
        "\nDOMINANT PLANAR WIRE TEST"
    )

    print(
        "--------------------------"
    )

    print(
        f"Faces        : "
        f"{face_map.Size()}"
    )

    print(
        f"Edges        : "
        f"{edge_map.Size()}"
    )

    print(
        f"Z=22 edges   : "
        f"{len(z22_edges)}"
    )

    # =========================================================
    # BUILD PLANAR GRAPH
    # =========================================================

    graph = build_planar_graph(
        z22_edges,
        edge_vertices,
    )

    # =========================================================
    # FIND DOMINANT CYCLE
    # =========================================================

    cycle, area = find_largest_cycle(
        graph,
        edge_vertices,
        vertex_map,
    )

    if cycle is None:

        print(
            "No closed planar cycle found."
        )

        return

    print(
        f"Dominant cycle edges: "
        f"{len(cycle)}"
    )

    print(
        f"Dominant cycle area : "
        f"{area:.6f}"
    )

    print(
        f"Cycle IDs           : "
        f"{list(cycle)}"
    )

    # =========================================================
    # ORDER EDGES
    # =========================================================

    ordered_edges = order_cycle_edges(
        cycle,
        edge_vertices,
    )

    print(
        f"Ordered edges       : "
        f"{ordered_edges}"
    )

    # =========================================================
    # BUILD B-REP WIRE
    # =========================================================

    wire_builder = (
        BRepBuilderAPI_MakeWire()
    )

    for edge_id in ordered_edges:

        edge = edge_map.FindKey(
            edge_id
        )

        wire_builder.Add(
            edge
        )

    if not wire_builder.IsDone():

        print(
            "Wire construction: FAILED"
        )

        return

    wire = wire_builder.Wire()

    print(
        "Wire construction: SUCCESS"
    )

    print(
        f"Wire null      : "
        f"{wire.IsNull()}"
    )

    # =========================================================
    # CLOSURE CHECK
    # =========================================================

    wire_vertices = []

    explorer = TopExp_Explorer(
        wire,
        TopAbs_VERTEX,
    )

    while explorer.More():

        vertex = explorer.Current()

        vertex_id = vertex_map.FindIndex(
            vertex
        )

        if vertex_id > 0:

            wire_vertices.append(
                vertex_id
            )

        explorer.Next()

    unique_vertices = list(
        dict.fromkeys(
            wire_vertices
        )
    )

    print(
        f"Wire vertices  : "
        f"{len(unique_vertices)}"
    )

    if wire_vertices:

        first = get_point(
            vertex_map,
            wire_vertices[0],
        )

        last = get_point(
            vertex_map,
            wire_vertices[-1],
        )

        print(
            f"First vertex  : "
            f"{first}"
        )

        print(
            f"Last vertex   : "
            f"{last}"
        )

    print(
        "\nSTATUS"
    )

    print(
        "------"
    )

    if not wire.IsNull():

        print(
            "VALID B-REP WIRE"
        )

    else:

        print(
            "INVALID WIRE"
        )


if __name__ == "__main__":
    main()