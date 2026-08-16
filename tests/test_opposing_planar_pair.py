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
from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
from OCC.Core.GeomAbs import GeomAbs_Plane
from OCC.Core.BRepGProp import brepgprop
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRep import BRep_Tool

from OCC.Core.TopAbs import (
    TopAbs_FACE,
    TopAbs_EDGE,
    TopAbs_VERTEX,
)

from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopTools import TopTools_IndexedMapOfShape
from OCC.Core.TopExp import topexp


STEP_FILE = "data/Part3.stp"

Z_TOLERANCE = 1e-5
AREA_TOLERANCE = 1e-4
NORMAL_TOLERANCE = 1e-6


def face_area(face):

    props = GProp_GProps()

    brepgprop.SurfaceProperties(
        face,
        props,
    )

    return props.Mass()


def face_center(face):

    props = GProp_GProps()

    brepgprop.SurfaceProperties(
        face,
        props,
    )

    center = props.CentreOfMass()

    return (
        center.X(),
        center.Y(),
        center.Z(),
    )


def get_plane_data(face):

    adaptor = BRepAdaptor_Surface(
        face,
        True,
    )

    if adaptor.GetType() != GeomAbs_Plane:
        return None

    plane = adaptor.Plane()

    location = plane.Location()
    direction = plane.Axis().Direction()

    return {
        "origin": (
            location.X(),
            location.Y(),
            location.Z(),
        ),
        "normal": (
            direction.X(),
            direction.Y(),
            direction.Z(),
        ),
    }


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


def find_opposing_planar_pair(
    face_map,
):

    planar_faces = []

    for face_id in range(
        1,
        face_map.Size() + 1,
    ):

        face = face_map.FindKey(
            face_id
        )

        plane = get_plane_data(
            face
        )

        if plane is None:
            continue

        normal = plane["normal"]

        # Only horizontal planes.
        if abs(
            abs(normal[2]) - 1.0
        ) > NORMAL_TOLERANCE:

            continue

        center = face_center(
            face
        )

        area = face_area(
            face
        )

        planar_faces.append({
            "id": face_id,
            "face": face,
            "area": area,
            "center": center,
            "normal": normal,
        })

    matches = []

    for i in range(
        len(planar_faces)
    ):

        for j in range(
            i + 1,
            len(planar_faces)
        ):

            a = planar_faces[i]
            b = planar_faces[j]

            # Same Z plane.
            if abs(
                a["center"][2]
                - b["center"][2]
            ) > Z_TOLERANCE:

                continue

            # Equal area.
            if abs(
                a["area"]
                - b["area"]
            ) > AREA_TOLERANCE:

                continue

            # Opposing normals.
            dot = sum(
                a["normal"][k]
                * b["normal"][k]
                for k in range(3)
            )

            if dot >= -0.999999:
                continue

            matches.append(
                (a, b)
            )

    return matches


def print_boundary(
    label,
    face,
    edge_map,
    vertex_map,
):

    edges = get_face_edges(
        face,
        edge_map,
    )

    print(
        f"\n{label} BOUNDARY"
    )

    print(
        "-" * (len(label) + 10)
    )

    print(
        f"Edges : {edges}"
    )

    for edge_id in edges:

        edge = edge_map.FindKey(
            edge_id
        )

        vertices = get_edge_vertices(
            edge,
            vertex_map,
        )

        print(
            f"\n  Edge {edge_id}: "
            f"{vertices}"
        )

        for vertex_id in vertices:

            point = vertex_point(
                vertex_id,
                vertex_map,
            )

            print(
                f"      V{vertex_id}: "
                f"("
                f"{point[0]:.6f}, "
                f"{point[1]:.6f}, "
                f"{point[2]:.6f}"
                f")"
            )

    return edges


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

    matches = find_opposing_planar_pair(
        face_map
    )

    print(
        "\nOPPOSING PLANAR PAIR TEST"
    )

    print(
        "-------------------------"
    )

    print(
        f"Planar pair candidates : "
        f"{len(matches)}"
    )

    if not matches:

        print(
            "\nNO UNIQUE OPPOSING PLANAR PAIR"
        )

        return

    for pair_index, (
        a,
        b,
    ) in enumerate(
        matches,
        start=1,
    ):

        print(
            f"\nPAIR {pair_index}"
        )

        print(
            "-------"
        )

        print(
            f"Face A       : {a['id']}"
        )

        print(
            f"Face B       : {b['id']}"
        )

        print(
            f"Area A       : "
            f"{a['area']:.6f}"
        )

        print(
            f"Area B       : "
            f"{b['area']:.6f}"
        )

        print(
            f"Z            : "
            f"{a['center'][2]:.6f}"
        )

        print(
            f"Normal A     : "
            f"{a['normal']}"
        )

        print(
            f"Normal B     : "
            f"{b['normal']}"
        )

        dx = (
            b["center"][0]
            - a["center"][0]
        )

        dy = (
            b["center"][1]
            - a["center"][1]
        )

        xy_distance = math.sqrt(
            dx * dx +
            dy * dy
        )

        print(
            f"XY distance : "
            f"{xy_distance:.6f}"
        )

        edges_a = print_boundary(
            "FACE A",
            a["face"],
            edge_map,
            vertex_map,
        )

        edges_b = print_boundary(
            "FACE B",
            b["face"],
            edge_map,
            vertex_map,
        )

        # -----------------------------------------------------
        # Shared boundary edges
        # -----------------------------------------------------

        shared = sorted(
            set(edges_a)
            & set(edges_b)
        )

        print(
            "\nSHARED BOUNDARY EDGES"
        )

        print(
            "---------------------"
        )

        print(
            f"Count : {len(shared)}"
        )

        print(
            f"IDs   : {shared}"
        )

        # -----------------------------------------------------
        # Boundary edge comparison
        # -----------------------------------------------------

        unique_a = sorted(
            set(edges_a)
            - set(edges_b)
        )

        unique_b = sorted(
            set(edges_b)
            - set(edges_a)
        )

        print(
            "\nUNIQUE BOUNDARY EDGES"
        )

        print(
            "---------------------"
        )

        print(
            f"Face A only : {unique_a}"
        )

        print(
            f"Face B only : {unique_b}"
        )


if __name__ == "__main__":
    main()