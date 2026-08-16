import os
import sys
import math
from collections import defaultdict

# ---------------------------------------------------------
# Project root
# ---------------------------------------------------------

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import (
    TopAbs_EDGE,
    TopAbs_VERTEX,
)
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRep import BRep_Tool
from OCC.Core.BRepBuilderAPI import (
    BRepBuilderAPI_MakeWire,
)
from OCC.Core.BRepAdaptor import (
    BRepAdaptor_Curve,
)

from geometry.topology import build_topology_maps


STEP_FILE = "data/Part3.stp"

Z_TARGET = 22.0
Z_TOLERANCE = 1e-6


def get_edge_vertices(edge, vertex_map):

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
            vertex_ids.append(
                vertex_id
            )

        explorer.Next()

    return list(
        dict.fromkeys(vertex_ids)
    )


def get_point(vertex_map, vertex_id):

    vertex = vertex_map.FindKey(
        vertex_id
    )

    point = BRep_Tool.Pnt(
        vertex
    )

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

        if abs(
            z - Z_TARGET
        ) > Z_TOLERANCE:

            return False

    return True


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


def order_cycle_vertices(
    cycle,
    edge_vertices,
):

    adjacency = defaultdict(
        list
    )

    for edge_id in cycle:

        v1, v2 = edge_vertices[
            edge_id
        ]

        adjacency[v1].append(
            (v2, edge_id)
        )

        adjacency[v2].append(
            (v1, edge_id)
        )

    start = min(
        adjacency.keys()
    )

    ordered_vertices = [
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


def order_cycle_edges(
    cycle,
    edge_vertices,
):

    """
    Order edges using canonical integer vertex IDs.

    This is the important correction.
    """

    adjacency = defaultdict(
        list
    )

    for edge_id in cycle:

        v1, v2 = edge_vertices[
            edge_id
        ]

        adjacency[v1].append(
            (v2, edge_id)
        )

        adjacency[v2].append(
            (v1, edge_id)
        )

    start_vertex = min(
        adjacency.keys()
    )

    ordered_edges = []

    current_vertex = start_vertex
    previous_edge = None

    while True:

        choices = [
            item
            for item in adjacency[
                current_vertex
            ]
            if item[1] != previous_edge
        ]

        if not choices:
            break

        next_vertex, edge_id = choices[0]

        if edge_id in ordered_edges:
            break

        ordered_edges.append(
            edge_id
        )

        previous_edge = edge_id
        current_vertex = next_vertex

        if current_vertex == start_vertex:
            break

    return ordered_edges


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


def find_dominant_cycle(
    edge_map,
    vertex_map,
):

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

    # ---------------------------------------------------------
    # Build graph
    # ---------------------------------------------------------

    adjacency = defaultdict(
        list
    )

    for edge_id in z22_edges:

        v1, v2 = edge_vertices[
            edge_id
        ]

        adjacency[v1].append(
            (v2, edge_id)
        )

        adjacency[v2].append(
            (v1, edge_id)
        )

    cycles = set()

    vertices = sorted(
        adjacency.keys()
    )

    def dfs(
        start,
        current,
        visited,
        path,
    ):

        for neighbor, edge_id in adjacency[
            current
        ]:

            if neighbor == start:

                if len(path) >= 3:

                    cycles.add(
                        canonical_cycle(
                            path
                        )
                    )

                continue

            if neighbor in visited:
                continue

            if neighbor < start:
                continue

            dfs(
                start,
                neighbor,
                visited | {
                    neighbor
                },
                path + [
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

    if not cycles:
        return None, {}, 0.0

    ranked = sorted(
        cycles,
        key=lambda cycle:
            calculate_area(
                cycle,
                edge_vertices,
                vertex_map,
            ),
        reverse=True,
    )

    best_cycle = ranked[0]

    area = calculate_area(
        best_cycle,
        edge_vertices,
        vertex_map,
    )

    return (
        best_cycle,
        edge_vertices,
        area,
    )


def build_wire(
    ordered_edges,
    edge_map,
):

    """
    Build a B-Rep wire from the already ordered
    canonical edge sequence.
    """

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

        return None

    return wire_builder.Wire()


def calculate_wire_length(wire):

    """
    Numerically estimate wire length using curve sampling.
    """

    explorer = TopExp_Explorer(
        wire,
        TopAbs_EDGE,
    )

    total_length = 0.0

    while explorer.More():

        edge = explorer.Current()

        try:

            curve = BRepAdaptor_Curve(
                edge
            )

            first = curve.FirstParameter()
            last = curve.LastParameter()

            samples = 100

            previous = curve.Value(
                first
            )

            edge_length = 0.0

            for i in range(
                1,
                samples + 1,
            ):

                parameter = (
                    first
                    + (
                        last - first
                    )
                    * i
                    / samples
                )

                current = curve.Value(
                    parameter
                )

                dx = (
                    current.X()
                    - previous.X()
                )

                dy = (
                    current.Y()
                    - previous.Y()
                )

                dz = (
                    current.Z()
                    - previous.Z()
                )

                edge_length += math.sqrt(
                    dx * dx
                    + dy * dy
                    + dz * dz
                )

                previous = current

            total_length += edge_length

        except Exception:
            pass

        explorer.Next()

    return total_length


def get_wire_vertices(
    wire,
    vertex_map,
):

    explorer = TopExp_Explorer(
        wire,
        TopAbs_VERTEX,
    )

    vertex_ids = []

    while explorer.More():

        vertex = explorer.Current()

        vertex_id = vertex_map.FindIndex(
            vertex
        )

        if vertex_id > 0:

            vertex_ids.append(
                vertex_id
            )

        explorer.Next()

    return vertex_ids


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
    # TOPOLOGY
    # =========================================================

    (
        face_map,
        edge_map,
        vertex_map,
    ) = build_topology_maps(
        shape
    )

    # =========================================================
    # DOMINANT CYCLE
    # =========================================================

    (
        cycle,
        edge_vertices,
        area,
    ) = find_dominant_cycle(
        edge_map,
        vertex_map,
    )

    if cycle is None:

        print(
            "No dominant planar cycle found."
        )

        return

    # =========================================================
    # ORDER EDGES
    # =========================================================

    ordered_edges = order_cycle_edges(
        cycle,
        edge_vertices,
    )

    # =========================================================
    # BUILD WIRE
    # =========================================================

    wire = build_wire(
        ordered_edges,
        edge_map,
    )

    # =========================================================
    # OUTPUT
    # =========================================================

    print(
        "\nDOMINANT WIRE METRICS"
    )

    print(
        "----------------------"
    )

    print(
        f"Candidate cycle edges : "
        f"{len(cycle)}"
    )

    print(
        f"Ordered edges         : "
        f"{len(ordered_edges)}"
    )

    print(
        f"Cycle area            : "
        f"{area:.6f}"
    )

    print(
        f"Cycle IDs             : "
        f"{list(cycle)}"
    )

    print(
        f"Ordered edge IDs      : "
        f"{ordered_edges}"
    )

    if wire is None:

        print(
            "\nWire construction     : FAILED"
        )

        return

    print(
        "\nWire construction     : SUCCESS"
    )

    print(
        f"Wire null             : "
        f"{wire.IsNull()}"
    )

    # =========================================================
    # WIRE EDGE COUNT
    # =========================================================

    wire_edge_explorer = TopExp_Explorer(
        wire,
        TopAbs_EDGE,
    )

    wire_edge_count = 0

    while wire_edge_explorer.More():

        wire_edge_count += 1

        wire_edge_explorer.Next()

    print(
        f"Wire edges            : "
        f"{wire_edge_count}"
    )

    # =========================================================
    # WIRE VERTICES
    # =========================================================

    wire_vertex_ids = get_wire_vertices(
        wire,
        vertex_map,
    )

    unique_vertex_ids = list(
        dict.fromkeys(
            wire_vertex_ids
        )
    )

    print(
        f"Wire vertices         : "
        f"{len(unique_vertex_ids)}"
    )

    # =========================================================
    # LENGTH
    # =========================================================

    length = calculate_wire_length(
        wire
    )

    print(
        f"Wire length           : "
        f"{length:.6f}"
    )

    # =========================================================
    # BOUNDING BOX FROM VERTICES
    # =========================================================

    points = [
        get_point(
            vertex_map,
            vertex_id,
        )
        for vertex_id in unique_vertex_ids
    ]

    if points:

        xs = [
            p[0]
            for p in points
        ]

        ys = [
            p[1]
            for p in points
        ]

        zs = [
            p[2]
            for p in points
        ]

        print(
            f"X range               : "
            f"{min(xs):.6f} "
            f"to "
            f"{max(xs):.6f}"
        )

        print(
            f"Y range               : "
            f"{min(ys):.6f} "
            f"to "
            f"{max(ys):.6f}"
        )

        print(
            f"Z range               : "
            f"{min(zs):.6f} "
            f"to "
            f"{max(zs):.6f}"
        )

    # =========================================================
    # FINAL VALIDATION
    # =========================================================

    print(
        "\nSTATUS"
    )

    print(
        "------"
    )

    if (
        not wire.IsNull()
        and wire_edge_count == len(cycle)
    ):

        print(
            "VALID COMPLETE DOMINANT WIRE"
        )

    elif not wire.IsNull():

        print(
            "WIRE VALID BUT INCOMPLETE"
        )

    else:

        print(
            "INVALID WIRE"
        )


if __name__ == "__main__":
    main()