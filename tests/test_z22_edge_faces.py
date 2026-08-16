import os
import sys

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
from OCC.Core.TopAbs import TopAbs_FACE, TopAbs_VERTEX
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRep import BRep_Tool

from geometry.topology import (
    build_topology_maps,
    build_face_edge_adjacency,
)

from geometry.normal_sampler import (
    sample_face_normals,
)


STEP_FILE = "data/Part3.stp"

Z_TARGET = 22.0
Z_TOLERANCE = 1e-6

DIRECTION = [
    0.0,
    0.0,
    1.0,
]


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


def get_edge_vertices(
    edge,
    vertex_map,
):

    explorer = TopExp_Explorer(
        edge,
        TopAbs_VERTEX,
    )

    result = []

    while explorer.More():

        vertex = explorer.Current()

        vertex_id = vertex_map.FindIndex(
            vertex
        )

        if vertex_id > 0:

            result.append(
                vertex_id
            )

        explorer.Next()

    return list(
        dict.fromkeys(result)
    )


def collect_face_normals(
    face,
):

    samples = sample_face_normals(
        face,
        5,
        5,
    )

    values = []

    for _, _, normal in samples:

        values.append(
            (
                normal.X(),
                normal.Y(),
                normal.Z(),
            )
        )

    return values


def face_statistics(
    face,
):

    normals = collect_face_normals(
        face
    )

    if not normals:

        return {
            "mean_dot": 0.0,
            "mean_abs_dot": 0.0,
            "positive": 0,
            "negative": 0,
            "neutral": 0,
        }

    dots = [
        n[2]
        for n in normals
    ]

    positive = sum(
        1
        for d in dots
        if d > 0.05
    )

    negative = sum(
        1
        for d in dots
        if d < -0.05
    )

    neutral = len(dots) - (
        positive + negative
    )

    return {
        "mean_dot": sum(dots)
        / len(dots),

        "mean_abs_dot":
            sum(abs(d) for d in dots)
            / len(dots),

        "positive": positive,
        "negative": negative,
        "neutral": neutral,
    }


def is_z22_edge(
    edge,
    vertex_map,
):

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

    face_edges, edge_faces = (
        build_face_edge_adjacency(
            shape
        )
    )

    # =========================================================
    # COLLECT FACE DATA
    # =========================================================

    face_data = {}

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    face_id = 0

    while explorer.More():

        face = explorer.Current()

        face_id += 1

        face_data[
            face_id
        ] = face_statistics(
            face
        )

        explorer.Next()

    # =========================================================
    # FIND Z=22 EDGES
    # =========================================================

    z22_edges = []

    for edge_id in range(
        1,
        edge_map.Size() + 1,
    ):

        edge = edge_map.FindKey(
            edge_id
        )

        if is_z22_edge(
            edge,
            vertex_map,
        ):

            z22_edges.append(
                edge_id
            )

    # =========================================================
    # OUTPUT
    # =========================================================

    print(
        "\nZ=22 EDGE / FACE INSPECTION"
    )

    print(
        "----------------------------"
    )

    print(
        f"Z=22 edges : "
        f"{len(z22_edges)}"
    )

    for edge_id in z22_edges:

        vertices = get_edge_vertices(
            edge_map.FindKey(
                edge_id
            ),
            vertex_map,
        )

        print(
            "\nEDGE "
            f"{edge_id}"
        )

        print(
            f"Vertices : "
            f"{vertices}"
        )

        for vertex_id in vertices:

            print(
                f"  V{vertex_id}: "
                f"{get_point(vertex_map, vertex_id)}"
            )

        neighboring_faces = (
            edge_faces.get(
                edge_id,
                []
            )
        )

        print(
            f"Faces : "
            f"{neighboring_faces}"
        )

        if not neighboring_faces:

            print(
                "  No neighboring faces"
            )

            continue

        for face_id in neighboring_faces:

            stats = face_data[
                face_id
            ]

            print(
                f"\n  FACE {face_id}"
            )

            print(
                f"    Mean dot     : "
                f"{stats['mean_dot']:.6f}"
            )

            print(
                f"    Mean |dot|   : "
                f"{stats['mean_abs_dot']:.6f}"
            )

            print(
                f"    Positive     : "
                f"{stats['positive']}"
            )

            print(
                f"    Negative     : "
                f"{stats['negative']}"
            )

            print(
                f"    Neutral      : "
                f"{stats['neutral']}"
            )


if __name__ == "__main__":
    main()