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
from OCC.Core.TopAbs import (
    TopAbs_EDGE,
    TopAbs_VERTEX,
)
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRep import BRep_Tool
from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepGProp import brepgprop_SurfaceProperties

from geometry.topology import build_topology_maps


STEP_FILE = "data/Part3.stp"

TARGET_FACE = 39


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


def get_face_edges(face, edge_map):

    explorer = TopExp_Explorer(
        face,
        TopAbs_EDGE,
    )

    edge_ids = []

    while explorer.More():

        edge = explorer.Current()

        edge_id = edge_map.FindIndex(
            edge
        )

        if edge_id > 0:
            edge_ids.append(
                edge_id
            )

        explorer.Next()

    return list(
        dict.fromkeys(edge_ids)
    )


def get_edge_vertices(
    edge,
    vertex_map,
):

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

            vertices.append(
                vertex_id
            )

        explorer.Next()

    return list(
        dict.fromkeys(vertices)
    )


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

    if TARGET_FACE > face_map.Size():

        raise RuntimeError(
            f"Face {TARGET_FACE} does not exist."
        )

    face = face_map.FindKey(
        TARGET_FACE
    )

    # =========================================================
    # SURFACE PROPERTIES
    # =========================================================

    props = GProp_GProps()

    brepgprop_SurfaceProperties(
        face,
        props,
    )

    area = props.Mass()

    center = props.CentreOfMass()

    # =========================================================
    # SURFACE TYPE
    # =========================================================

    adaptor = BRepAdaptor_Surface(
        face
    )

    surface_type = (
        adaptor.GetType()
    )

    # =========================================================
    # BOUNDARY EDGES
    # =========================================================

    edge_ids = get_face_edges(
        face,
        edge_map,
    )

    # =========================================================
    # OUTPUT
    # =========================================================

    print(
        "\nFACE 39 GEOMETRY"
    )

    print(
        "-----------------"
    )

    print(
        f"Face ID       : "
        f"{TARGET_FACE}"
    )

    print(
        f"Area          : "
        f"{area:.6f}"
    )

    print(
        f"Center        : "
        f"("
        f"{center.X():.6f}, "
        f"{center.Y():.6f}, "
        f"{center.Z():.6f}"
        f")"
    )

    print(
        f"Surface type  : "
        f"{surface_type}"
    )

    print(
        f"Boundary edges: "
        f"{len(edge_ids)}"
    )

    print(
        f"Edge IDs      : "
        f"{edge_ids}"
    )

    # =========================================================
    # EDGE DETAILS
    # =========================================================

    print(
        "\nBOUNDARY EDGE DETAILS"
    )

    print(
        "---------------------"
    )

    all_points = []

    for edge_id in edge_ids:

        edge = edge_map.FindKey(
            edge_id
        )

        vertices = get_edge_vertices(
            edge,
            vertex_map,
        )

        print(
            f"\nEDGE {edge_id}"
        )

        print(
            f"Vertices: "
            f"{vertices}"
        )

        for vertex_id in vertices:

            point = get_point(
                vertex_map,
                vertex_id,
            )

            all_points.append(
                point
            )

            print(
                f"  V{vertex_id}: "
                f"("
                f"{point[0]:.6f}, "
                f"{point[1]:.6f}, "
                f"{point[2]:.6f}"
                f")"
            )

    # =========================================================
    # BOUNDING BOX
    # =========================================================

    if all_points:

        xs = [
            p[0]
            for p in all_points
        ]

        ys = [
            p[1]
            for p in all_points
        ]

        zs = [
            p[2]
            for p in all_points
        ]

        print(
            "\nBOUNDING BOX"
        )

        print(
            "------------"
        )

        print(
            f"X : "
            f"{min(xs):.6f} "
            f"to "
            f"{max(xs):.6f}"
        )

        print(
            f"Y : "
            f"{min(ys):.6f} "
            f"to "
            f"{max(ys):.6f}"
        )

        print(
            f"Z : "
            f"{min(zs):.6f} "
            f"to "
            f"{max(zs):.6f}"
        )


if __name__ == "__main__":
    main()