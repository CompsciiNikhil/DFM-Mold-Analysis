import os
import sys
import math

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Section
from OCC.Core.gp import gp_Pln, gp_Pnt, gp_Dir
from OCC.Core.TopAbs import (
    TopAbs_EDGE,
    TopAbs_VERTEX,
)
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRep import BRep_Tool


STEP_FILE = "data/Part3.stp"

Z_LEVELS = [
    21.90,
    21.99,
    22.00,
    22.01,
    22.10,
]


def load_shape():

    reader = STEPControl_Reader()

    if reader.ReadFile(
        STEP_FILE
    ) != IFSelect_RetDone:

        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    return reader.OneShape()


def vertex_point(vertex):

    point = BRep_Tool.Pnt(vertex)

    return (
        point.X(),
        point.Y(),
        point.Z(),
    )


def edge_vertices(edge):

    vertices = []

    explorer = TopExp_Explorer(
        edge,
        TopAbs_VERTEX,
    )

    while explorer.More():

        vertex = explorer.Current()

        vertices.append(
            vertex_point(vertex)
        )

        explorer.Next()

    return vertices


def edge_length(edge):

    points = edge_vertices(edge)

    if len(points) < 2:
        return 0.0

    p1 = points[0]
    p2 = points[-1]

    return math.sqrt(
        (p2[0] - p1[0]) ** 2
        + (p2[1] - p1[1]) ** 2
        + (p2[2] - p1[2]) ** 2
    )


def section_at_z(shape, z):

    plane = gp_Pln(
        gp_Pnt(
            0.0,
            0.0,
            z,
        ),
        gp_Dir(
            0.0,
            0.0,
            1.0,
        ),
    )

    section = BRepAlgoAPI_Section(
        shape,
        plane,
        False,
    )

    section.Build()

    if not section.IsDone():

        raise RuntimeError(
            f"Section failed at Z={z}"
        )

    return section.Shape()


def collect_edges(section):

    edges = []

    explorer = TopExp_Explorer(
        section,
        TopAbs_EDGE,
    )

    while explorer.More():

        edges.append(
            explorer.Current()
        )

        explorer.Next()

    return edges


def edge_key(edge):

    vertices = edge_vertices(edge)

    if len(vertices) < 2:
        return None

    a = vertices[0]
    b = vertices[-1]

    a = (
        round(a[0], 7),
        round(a[1], 7),
        round(a[2], 7),
    )

    b = (
        round(b[0], 7),
        round(b[1], 7),
        round(b[2], 7),
    )

    return tuple(
        sorted(
            [a, b]
        )
    )


def build_graph(edges):

    graph = {}

    for index, edge in enumerate(edges):

        vertices = edge_vertices(edge)

        if len(vertices) < 2:
            continue

        a = tuple(
            round(value, 7)
            for value in vertices[0]
        )

        b = tuple(
            round(value, 7)
            for value in vertices[-1]
        )

        graph.setdefault(a, []).append(
            (index, b)
        )

        graph.setdefault(b, []).append(
            (index, a)
        )

    return graph


def find_closed_components(edges):

    graph = build_graph(edges)

    visited_edges = set()
    components = []

    for start_index in range(
        len(edges)
    ):

        if start_index in visited_edges:
            continue

        stack = [start_index]
        component_edges = set()

        while stack:

            current = stack.pop()

            if current in visited_edges:
                continue

            visited_edges.add(current)
            component_edges.add(current)

            vertices = edge_vertices(
                edges[current]
            )

            if len(vertices) < 2:
                continue

            a = tuple(
                round(value, 7)
                for value in vertices[0]
            )

            b = tuple(
                round(value, 7)
                for value in vertices[-1]
            )

            for vertex in (a, b):

                for neighbor_index, _ in graph.get(
                    vertex,
                    [],
                ):

                    if (
                        neighbor_index
                        not in visited_edges
                    ):
                        stack.append(
                            neighbor_index
                        )

        components.append(
            sorted(component_edges)
        )

    closed = []

    for component in components:

        degree = {}

        for edge_index in component:

            vertices = edge_vertices(
                edges[edge_index]
            )

            if len(vertices) < 2:
                continue

            a = tuple(
                round(value, 7)
                for value in vertices[0]
            )

            b = tuple(
                round(value, 7)
                for value in vertices[-1]
            )

            degree[a] = degree.get(a, 0) + 1
            degree[b] = degree.get(b, 0) + 1

        if degree and all(
            value == 2
            for value in degree.values()
        ):
            closed.append(component)

    return closed


def order_component_edges(
    edges,
    component,
):

    if not component:
        return []

    edge_vertices_map = {}

    vertex_to_edges = {}

    for index in component:

        vertices = edge_vertices(
            edges[index]
        )

        if len(vertices) < 2:
            continue

        a = tuple(
            round(value, 7)
            for value in vertices[0]
        )

        b = tuple(
            round(value, 7)
            for value in vertices[-1]
        )

        edge_vertices_map[index] = (
            a,
            b,
        )

        vertex_to_edges.setdefault(
            a,
            [],
        ).append(index)

        vertex_to_edges.setdefault(
            b,
            [],
        ).append(index)

    start = component[0]

    ordered = [start]
    used = {start}

    current_vertex = (
        edge_vertices_map[start][1]
    )

    while len(ordered) < len(component):

        candidates = vertex_to_edges.get(
            current_vertex,
            [],
        )

        next_edge = None

        for candidate in candidates:

            if candidate not in used:

                next_edge = candidate
                break

        if next_edge is None:
            break

        ordered.append(
            next_edge
        )

        used.add(
            next_edge
        )

        a, b = edge_vertices_map[
            next_edge
        ]

        if a == current_vertex:
            current_vertex = b
        else:
            current_vertex = a

    return ordered


def component_points(
    edges,
    ordered,
):

    points = []

    if not ordered:
        return points

    first_vertices = edge_vertices(
        edges[ordered[0]]
    )

    if len(first_vertices) < 2:
        return points

    start = first_vertices[0]
    current = first_vertices[1]

    points.append(start)
    points.append(current)

    for edge_index in ordered[1:]:

        vertices = edge_vertices(
            edges[edge_index]
        )

        if len(vertices) < 2:
            continue

        a = vertices[0]
        b = vertices[-1]

        current_tuple = tuple(
            round(value, 7)
            for value in current
        )

        a_tuple = tuple(
            round(value, 7)
            for value in a
        )

        if a_tuple == current_tuple:

            current = b

        else:

            current = a

        points.append(
            current
        )

    return points


def polygon_area_xy(points):

    if len(points) < 3:
        return 0.0

    area = 0.0

    for i in range(
        len(points)
    ):

        x1 = points[i][0]
        y1 = points[i][1]

        x2 = points[
            (i + 1) % len(points)
        ][0]

        y2 = points[
            (i + 1) % len(points)
        ][1]

        area += (
            x1 * y2
            - x2 * y1
        )

    return abs(area) * 0.5


def analyze_z(shape, z):

    section = section_at_z(
        shape,
        z,
    )

    edges = collect_edges(
        section
    )

    closed_components = (
        find_closed_components(
            edges
        )
    )

    loops = []

    for component in closed_components:

        ordered = order_component_edges(
            edges,
            component,
        )

        points = component_points(
            edges,
            ordered,
        )

        area = polygon_area_xy(
            points
        )

        length = sum(
            edge_length(
                edges[index]
            )
            for index in component
        )

        loops.append(
            {
                "edges": len(component),
                "length": length,
                "area": area,
                "points": points,
            }
        )

    loops.sort(
        key=lambda item: item["area"],
        reverse=True,
    )

    return edges, loops


def main():

    shape = load_shape()

    print(
        "\nZ=22 CROSS-SECTION LOOP ANALYSIS"
    )

    print(
        "--------------------------------"
    )

    print(
        "Closed planar loops around Z=22"
    )

    for z in Z_LEVELS:

        edges, loops = analyze_z(
            shape,
            z,
        )

        print(
            f"\nZ = {z:.2f}"
        )

        print(
            f"Section edges : {len(edges)}"
        )

        print(
            f"Closed loops  : {len(loops)}"
        )

        if not loops:

            print(
                "  No closed loops found."
            )

            continue

        print(
            "\n  LOOP RANKING"
        )

        print(
            "  ------------"
        )

        for i, loop in enumerate(
            loops[:10],
            start=1,
        ):

            print(
                f"  {i:2d}. "
                f"Area={loop['area']:.6f} | "
                f"Edges={loop['edges']:2d} | "
                f"Length={loop['length']:.6f}"
            )

            points = loop["points"]

            if points:

                xs = [
                    p[0]
                    for p in points
                ]

                ys = [
                    p[1]
                    for p in points
                ]

                print(
                    f"      X: "
                    f"{min(xs):.6f} "
                    f"to "
                    f"{max(xs):.6f}"
                )

                print(
                    f"      Y: "
                    f"{min(ys):.6f} "
                    f"to "
                    f"{max(ys):.6f}"
                )


if __name__ == "__main__":
    main()