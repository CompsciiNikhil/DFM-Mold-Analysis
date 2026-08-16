import math

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_VERTEX
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRep import BRep_Tool

from geometry.topology import build_topology_maps


STEP_FILE = "data/Part3.stp"

Z_TARGET = 22.0

Z22_EDGES = [
    36,
    920,
    122,
    123,
    834,
    914,
    96,
    833,
    921,
    815,
    919,
    811,
    886,
    832,
]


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

    return list(dict.fromkeys(vertices))


def get_point(vertex_map, vertex_id):

    vertex = vertex_map.FindKey(
        vertex_id
    )

    point = BRep_Tool.Pnt(vertex)

    return (
        point.X(),
        point.Y(),
        point.Z(),
    )


def distance(p1, p2):

    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    dz = p2[2] - p1[2]

    return math.sqrt(
        dx * dx +
        dy * dy +
        dz * dz
    )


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

    # ---------------------------------------------------------
    # Build ordered contour using vertex connectivity
    # ---------------------------------------------------------

    edge_vertices = {}

    for edge_id in Z22_EDGES:

        edge = edge_map.FindKey(
            edge_id
        )

        edge_vertices[edge_id] = (
            get_edge_vertices(
                edge,
                vertex_map,
            )
        )

    vertex_to_edges = {}

    for edge_id, vertices in (
        edge_vertices.items()
    ):

        for vertex_id in vertices:

            vertex_to_edges.setdefault(
                vertex_id,
                []
            ).append(edge_id)

    # ---------------------------------------------------------
    # Start from first edge
    # ---------------------------------------------------------

    start_edge = Z22_EDGES[0]

    start_vertices = edge_vertices[
        start_edge
    ]

    start_vertex = start_vertices[0]

    ordered_edges = [
        start_edge
    ]

    ordered_vertices = [
        start_vertex
    ]

    current_vertex = (
        start_vertices[1]
        if start_vertices[0] == start_vertex
        else start_vertices[0]
    )

    ordered_vertices.append(
        current_vertex
    )

    previous_edge = start_edge

    while True:

        connected = vertex_to_edges.get(
            current_vertex,
            []
        )

        next_edges = [
            edge_id
            for edge_id in connected
            if edge_id != previous_edge
        ]

        if not next_edges:
            break

        next_edge = next_edges[0]

        if next_edge == start_edge:
            break

        ordered_edges.append(
            next_edge
        )

        vertices = edge_vertices[
            next_edge
        ]

        if vertices[0] == current_vertex:

            next_vertex = vertices[1]

        else:

            next_vertex = vertices[0]

        ordered_vertices.append(
            next_vertex
        )

        previous_edge = next_edge
        current_vertex = next_vertex

        if current_vertex == start_vertex:
            break

    # ---------------------------------------------------------
    # Metrics
    # ---------------------------------------------------------

    points = [
        get_point(
            vertex_map,
            vertex_id
        )
        for vertex_id in ordered_vertices
    ]

    total_length = 0.0

    for i in range(
        len(points) - 1
    ):

        total_length += distance(
            points[i],
            points[i + 1]
        )

    xs = [
        point[0]
        for point in points
    ]

    ys = [
        point[1]
        for point in points
    ]

    zs = [
        point[2]
        for point in points
    ]

    print(
        "\nZ=22 PARTING CONTOUR METRICS"
    )

    print(
        "-----------------------------"
    )

    print(
        f"Edges       : "
        f"{len(ordered_edges)}"
    )

    print(
        f"Points      : "
        f"{len(points)}"
    )

    print(
        f"Closed      : "
        f"{points[0] == points[-1]}"
    )

    print(
        f"Length      : "
        f"{total_length:.6f}"
    )

    print(
        f"X range     : "
        f"{min(xs):.6f} "
        f"to "
        f"{max(xs):.6f}"
    )

    print(
        f"Y range     : "
        f"{min(ys):.6f} "
        f"to "
        f"{max(ys):.6f}"
    )

    print(
        f"Z range     : "
        f"{min(zs):.6f} "
        f"to "
        f"{max(zs):.6f}"
    )

    print(
        "\nOrdered edges:"
    )

    print(
        ordered_edges
    )


if __name__ == "__main__":
    main()