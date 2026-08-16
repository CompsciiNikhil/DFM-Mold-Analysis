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

from OCC.Core.TopAbs import (
    TopAbs_FACE,
    TopAbs_EDGE,
    TopAbs_VERTEX,
)

from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopTools import TopTools_IndexedMapOfShape
from OCC.Core.TopExp import topexp

from OCC.Core.BRep import BRep_Tool


STEP_FILE = "data/Part3.stp"

FACE_A_ID = 326
FACE_B_ID = 367

TOLERANCE = 1e-5


def build_face_map(shape):

    face_map = TopTools_IndexedMapOfShape()

    topexp.MapShapes(
        shape,
        TopAbs_FACE,
        face_map,
    )

    return face_map


def build_edge_map(shape):

    edge_map = TopTools_IndexedMapOfShape()

    topexp.MapShapes(
        shape,
        TopAbs_EDGE,
        edge_map,
    )

    return edge_map


def build_vertex_map(shape):

    vertex_map = TopTools_IndexedMapOfShape()

    topexp.MapShapes(
        shape,
        TopAbs_VERTEX,
        vertex_map,
    )

    return vertex_map


def get_face_edges(
    face,
    edge_map,
):

    edges = []

    explorer = TopExp_Explorer(
        face,
        TopAbs_EDGE,
    )

    while explorer.More():

        edge = explorer.Current()

        edge_id = edge_map.FindIndex(
            edge
        )

        if edge_id > 0:
            edges.append(edge_id)

        explorer.Next()

    return edges


def get_edge_vertices(
    edge,
    vertex_map,
):

    vertices = []

    explorer = TopExp_Explorer(
        edge,
        TopAbs_VERTEX,
    )

    while explorer.More():

        vertex = explorer.Current()

        vertex_id = vertex_map.FindIndex(
            vertex
        )

        if vertex_id > 0:
            vertices.append(vertex_id)

        explorer.Next()

    return vertices


def vertex_point(
    vertex_id,
    vertex_map,
):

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


def unique_face_vertices(
    face,
    edge_map,
    vertex_map,
):

    vertex_ids = set()

    edges = get_face_edges(
        face,
        edge_map,
    )

    for edge_id in edges:

        edge = edge_map.FindKey(
            edge_id
        )

        vertices = get_edge_vertices(
            edge,
            vertex_map,
        )

        for vertex_id in vertices:
            vertex_ids.add(
                vertex_id
            )

    return sorted(
        vertex_ids
    )


def distance(p1, p2):

    return math.sqrt(
        (p1[0] - p2[0]) ** 2
        + (p1[1] - p2[1]) ** 2
        + (p1[2] - p2[2]) ** 2
    )


def rotated_180(point):

    return (
        -point[0],
        -point[1],
        point[2],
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

    face_map = build_face_map(
        shape
    )

    edge_map = build_edge_map(
        shape
    )

    vertex_map = build_vertex_map(
        shape
    )

    face_a = face_map.FindKey(
        FACE_A_ID
    )

    face_b = face_map.FindKey(
        FACE_B_ID
    )

    vertices_a = unique_face_vertices(
        face_a,
        edge_map,
        vertex_map,
    )

    vertices_b = unique_face_vertices(
        face_b,
        edge_map,
        vertex_map,
    )

    points_a = [
        vertex_point(
            vertex_id,
            vertex_map,
        )
        for vertex_id in vertices_a
    ]

    points_b = [
        vertex_point(
            vertex_id,
            vertex_map,
        )
        for vertex_id in vertices_b
    ]

    print(
        "\nOPPOSING PLANAR PAIR SYMMETRY"
    )

    print(
        "------------------------------"
    )

    print(
        f"Face A : {FACE_A_ID}"
    )

    print(
        f"Face B : {FACE_B_ID}"
    )

    print(
        f"Face A vertices : {len(points_a)}"
    )

    print(
        f"Face B vertices : {len(points_b)}"
    )

    print(
        "\nVERTEX CORRESPONDENCE"
    )

    print(
        "---------------------"
    )

    matched = 0

    max_error = 0.0

    total_error = 0.0

    for vertex_id_a, point_a in zip(
        vertices_a,
        points_a,
    ):

        target = rotated_180(
            point_a
        )

        best_id = None
        best_point = None
        best_error = float(
            "inf"
        )

        for vertex_id_b, point_b in zip(
            vertices_b,
            points_b,
        ):

            error = distance(
                target,
                point_b,
            )

            if error < best_error:

                best_error = error
                best_id = vertex_id_b
                best_point = point_b

        print(
            f"\nV{vertex_id_a}"
        )

        print(
            f"  Original : "
            f"({point_a[0]:.6f}, "
            f"{point_a[1]:.6f}, "
            f"{point_a[2]:.6f})"
        )

        print(
            f"  Rotated  : "
            f"({target[0]:.6f}, "
            f"{target[1]:.6f}, "
            f"{target[2]:.6f})"
        )

        print(
            f"  Match    : "
            f"V{best_id}"
        )

        print(
            f"  Actual   : "
            f"({best_point[0]:.6f}, "
            f"{best_point[1]:.6f}, "
            f"{best_point[2]:.6f})"
        )

        print(
            f"  Error    : "
            f"{best_error:.9f}"
        )

        if best_error <= TOLERANCE:

            matched += 1

        max_error = max(
            max_error,
            best_error,
        )

        total_error += best_error

    print(
        "\nSYMMETRY SUMMARY"
    )

    print(
        "----------------"
    )

    print(
        f"Matched vertices : "
        f"{matched}/{len(points_a)}"
    )

    print(
        f"Maximum error    : "
        f"{max_error:.9f}"
    )

    print(
        f"Total error      : "
        f"{total_error:.9f}"
    )

    if (
        matched == len(points_a)
        and len(points_a)
        == len(points_b)
        and max_error <= TOLERANCE
    ):

        print(
            "\nSTATUS"
        )

        print(
            "------"
        )

        print(
            "EXACT 180-DEGREE XY SYMMETRY"
        )

    else:

        print(
            "\nSTATUS"
        )

        print(
            "------"
        )

        print(
            "NOT EXACTLY SYMMETRIC"
        )


if __name__ == "__main__":
    main()