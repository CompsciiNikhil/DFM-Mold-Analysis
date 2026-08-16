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
    TopAbs_FACE,
    TopAbs_EDGE,
    TopAbs_VERTEX,
)

from OCC.Core.TopExp import TopExp_Explorer

from OCC.Core.BRep import BRep_Tool
from OCC.Core.BRepGProp import brepgprop
from OCC.Core.GProp import GProp_GProps

from OCC.Core.GeomAbs import (
    GeomAbs_Plane,
    GeomAbs_Cylinder,
    GeomAbs_Cone,
    GeomAbs_Sphere,
    GeomAbs_Torus,
)

from OCC.Core.BRepAdaptor import BRepAdaptor_Surface


STEP_FILE = "data/Part3.stp"

Z_LEVELS = [
    21.99,
    22.01,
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


def get_face_area(face):

    props = GProp_GProps()

    brepgprop.SurfaceProperties(
        face,
        props,
    )

    return props.Mass()


def get_surface_type(face):

    surface = BRepAdaptor_Surface(
        face,
        True,
    )

    surface_type = surface.GetType()

    names = {
        GeomAbs_Plane: "PLANE",
        GeomAbs_Cylinder: "CYLINDER",
        GeomAbs_Cone: "CONE",
        GeomAbs_Sphere: "SPHERE",
        GeomAbs_Torus: "TORUS",
    }

    return names.get(
        surface_type,
        str(surface_type),
    )


def get_face_z_range(face):

    surface = BRepAdaptor_Surface(
        face,
        True,
    )

    u_min = surface.FirstUParameter()
    u_max = surface.LastUParameter()

    v_min = surface.FirstVParameter()
    v_max = surface.LastVParameter()

    z_values = []

    u_values = [
        u_min,
        (u_min + u_max) / 2.0,
        u_max,
    ]

    v_values = [
        v_min,
        (v_min + v_max) / 2.0,
        v_max,
    ]

    for u in u_values:

        for v in v_values:

            try:

                point = surface.Value(
                    u,
                    v,
                )

                z_values.append(
                    point.Z()
                )

            except Exception:
                pass

    if not z_values:
        return None, None

    return (
        min(z_values),
        max(z_values),
    )


def get_face_center(face):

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


def get_face_normal(face):

    surface = BRepAdaptor_Surface(
        face,
        True,
    )

    if surface.GetType() != GeomAbs_Plane:
        return None

    plane = surface.Plane()

    direction = plane.Axis().Direction()

    return (
        direction.X(),
        direction.Y(),
        direction.Z(),
    )


def get_face_edges(face):

    edges = []

    explorer = TopExp_Explorer(
        face,
        TopAbs_EDGE,
    )

    while explorer.More():

        edges.append(
            explorer.Current()
        )

        explorer.Next()

    return edges


def get_edge_z_range(edge):

    z_values = []

    explorer = TopExp_Explorer(
        edge,
        TopAbs_VERTEX,
    )

    while explorer.More():

        vertex = explorer.Current()

        point = BRep_Tool.Pnt(
            vertex
        )

        z_values.append(
            point.Z()
        )

        explorer.Next()

    if not z_values:
        return None, None

    return (
        min(z_values),
        max(z_values),
    )


def collect_faces(shape):

    faces = []

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    face_id = 0

    while explorer.More():

        face = explorer.Current()

        face_id += 1

        faces.append(
            (
                face_id,
                face,
            )
        )

        explorer.Next()

    return faces


def face_intersects_z(
    face,
    z,
    tolerance=1e-5,
):

    z_min, z_max = get_face_z_range(
        face
    )

    if z_min is None:
        return False

    return (
        z_min - tolerance
        <= z
        <= z_max + tolerance
    )


def print_face(
    face_id,
    face,
    z,
):

    area = get_face_area(
        face
    )

    surface_type = get_surface_type(
        face
    )

    center = get_face_center(
        face
    )

    z_min, z_max = get_face_z_range(
        face
    )

    normal = get_face_normal(
        face
    )

    print(
        f"\nFACE {face_id}"
    )

    print(
        "------------------------------"
    )

    print(
        f"Surface type : "
        f"{surface_type}"
    )

    print(
        f"Area         : "
        f"{area:.6f}"
    )

    print(
        f"Center       : "
        f"({center[0]:.6f}, "
        f"{center[1]:.6f}, "
        f"{center[2]:.6f})"
    )

    if z_min is not None:

        print(
            f"Z range      : "
            f"{z_min:.6f} "
            f"to "
            f"{z_max:.6f}"
        )

    if normal is not None:

        print(
            f"Normal       : "
            f"({normal[0]:.6f}, "
            f"{normal[1]:.6f}, "
            f"{normal[2]:.6f})"
        )

    edges = get_face_edges(
        face
    )

    print(
        f"Boundary edges : "
        f"{len(edges)}"
    )

    # Print edges that actually cross
    # or lie on the requested Z level.
    transition_edges = []

    for edge in edges:

        edge_min, edge_max = (
            get_edge_z_range(edge)
        )

        if edge_min is None:
            continue

        if (
            edge_min - 1e-5
            <= z
            <= edge_max + 1e-5
        ):

            transition_edges.append(
                edge
            )

    print(
        f"Edges touching Z={z:.2f}: "
        f"{len(transition_edges)}"
    )


def main():

    shape = load_shape()

    faces = collect_faces(
        shape
    )

    print(
        "\nZ=22 TRANSITION FACE ANALYSIS"
    )

    print(
        "------------------------------"
    )

    print(
        f"Total faces : {len(faces)}"
    )

    for z in Z_LEVELS:

        print(
            f"\n\nZ = {z:.2f}"
        )

        print(
            "=============================="
        )

        intersecting = []

        for face_id, face in faces:

            if face_intersects_z(
                face,
                z,
            ):

                intersecting.append(
                    (
                        face_id,
                        face,
                    )
                )

        print(
            f"Faces intersecting "
            f"Z={z:.2f}: "
            f"{len(intersecting)}"
        )

        # Largest faces first.
        intersecting.sort(
            key=lambda item:
                get_face_area(
                    item[1]
                ),
            reverse=True,
        )

        for face_id, face in intersecting:

            print_face(
                face_id,
                face,
                z,
            )


if __name__ == "__main__":
    main()