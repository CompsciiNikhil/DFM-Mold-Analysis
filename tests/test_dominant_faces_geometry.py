import os
import sys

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
from OCC.Core.BRepGProp import brepgprop
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
from OCC.Core.GeomAbs import (
    GeomAbs_Plane,
    GeomAbs_Cylinder,
)

from geometry.topology import build_topology_maps


STEP_FILE = "data/Part3.stp"

TARGET_FACES = [
    367,
    326,
]


DOMINANT_WIRE = {
    920,
    914,
    919,
    886,
    921,
    96,
    833,
    811,
    832,
    815,
    834,
}


def surface_name(surface_type):

    if surface_type == GeomAbs_Plane:
        return "PLANE"

    if surface_type == GeomAbs_Cylinder:
        return "CYLINDER"

    return str(surface_type)


def vertex_point(vertex):

    from OCC.Core.BRep import BRep_Tool

    point = BRep_Tool.Pnt(vertex)

    return (
        point.X(),
        point.Y(),
        point.Z(),
    )


def edge_vertices(edge, vertex_map):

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

        point = vertex_point(vertex)

        vertices.append(
            (
                vertex_id,
                point,
            )
        )

        explorer.Next()

    return vertices


def edge_length(edge):

    props = GProp_GProps()

    brepgprop.LinearProperties(
        edge,
        props,
    )

    return props.Mass()


def face_area(face):

    props = GProp_GProps()

    brepgprop.SurfaceProperties(
        face,
        props,
    )

    return props.Mass()


def main():

    # =====================================================
    # LOAD STEP
    # =====================================================

    reader = STEPControl_Reader()

    if reader.ReadFile(
        STEP_FILE
    ) != IFSelect_RetDone:

        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    shape = reader.OneShape()

    # =====================================================
    # TOPOLOGY
    # =====================================================

    (
        face_map,
        edge_map,
        vertex_map,
    ) = build_topology_maps(shape)

    print(
        "\nDOMINANT FACE GEOMETRY"
    )

    print(
        "----------------------"
    )

    print(
        f"Target faces : "
        f"{TARGET_FACES}"
    )

    print()

    # =====================================================
    # INSPECT TARGET FACES
    # =====================================================

    for face_id in TARGET_FACES:

        face = face_map.FindKey(
            face_id
        )

        print(
            f"FACE {face_id}"
        )

        print(
            "-" * 30
        )

        print(
            f"Area : "
            f"{face_area(face):.6f}"
        )

        # -------------------------------------------------
        # Surface
        # -------------------------------------------------

        adaptor = BRepAdaptor_Surface(
            face,
            True,
        )

        surface_type = adaptor.GetType()

        print(
            f"Surface type : "
            f"{surface_name(surface_type)}"
        )

        # -------------------------------------------------
        # Bounds
        # -------------------------------------------------

        u_min = adaptor.FirstUParameter()
        u_max = adaptor.LastUParameter()

        v_min = adaptor.FirstVParameter()
        v_max = adaptor.LastVParameter()

        print(
            f"U range : "
            f"{u_min:.6f} "
            f"to "
            f"{u_max:.6f}"
        )

        print(
            f"V range : "
            f"{v_min:.6f} "
            f"to "
            f"{v_max:.6f}"
        )

        # -------------------------------------------------
        # Boundary edges
        # -------------------------------------------------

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

            if edge_id not in edge_ids:

                edge_ids.append(
                    edge_id
                )

            explorer.Next()

        print(
            f"\nBoundary edges : "
            f"{len(edge_ids)}"
        )

        print(
            f"Edge IDs       : "
            f"{edge_ids}"
        )

        # -------------------------------------------------
        # Detailed edge information
        # -------------------------------------------------

        print(
            "\nBOUNDARY EDGE DETAILS"
        )

        for edge_id in edge_ids:

            edge = edge_map.FindKey(
                edge_id
            )

            vertices = edge_vertices(
                edge,
                vertex_map,
            )

            marker = (
                " <-- DOMINANT WIRE"
                if edge_id in DOMINANT_WIRE
                else ""
            )

            print()
            print(
                f"EDGE {edge_id}"
                f"{marker}"
            )

            print(
                f"Length : "
                f"{edge_length(edge):.6f}"
            )

            for vertex_id, point in vertices:

                print(
                    f"  V{vertex_id}: "
                    f"("
                    f"{point[0]:.6f}, "
                    f"{point[1]:.6f}, "
                    f"{point[2]:.6f}"
                    f")"
                )

        print()

    # =====================================================
    # COMPARE THE TWO FACES
    # =====================================================

    print(
        "FACE COMPARISON"
    )

    print(
        "---------------"
    )

    face_a = face_map.FindKey(
        TARGET_FACES[0]
    )

    face_b = face_map.FindKey(
        TARGET_FACES[1]
    )

    adaptor_a = BRepAdaptor_Surface(
        face_a,
        True,
    )

    adaptor_b = BRepAdaptor_Surface(
        face_b,
        True,
    )

    print(
        f"Face {TARGET_FACES[0]} "
        f"type : "
        f"{surface_name(adaptor_a.GetType())}"
    )

    print(
        f"Face {TARGET_FACES[1]} "
        f"type : "
        f"{surface_name(adaptor_b.GetType())}"
    )

    print()

    print(
        "Dominant-wire edges belonging "
        "to each face:"
    )

    for face_id in TARGET_FACES:

        face = face_map.FindKey(
            face_id
        )

        explorer = TopExp_Explorer(
            face,
            TopAbs_EDGE,
        )

        matching = []

        while explorer.More():

            edge = explorer.Current()

            edge_id = edge_map.FindIndex(
                edge
            )

            if edge_id in DOMINANT_WIRE:
                matching.append(
                    edge_id
                )

            explorer.Next()

        print(
            f"Face {face_id}: "
            f"{matching}"
        )


if __name__ == "__main__":
    main()