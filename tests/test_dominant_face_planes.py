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

from geometry.topology import build_topology_maps


STEP_FILE = "data/Part3.stp"

FACE_A = 367
FACE_B = 326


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


def normalize(vector):

    length = math.sqrt(
        sum(
            value * value
            for value in vector
        )
    )

    if length == 0:
        return vector

    return tuple(
        value / length
        for value in vector
    )


def dot(a, b):

    return sum(
        x * y
        for x, y in zip(a, b)
    )


def cross(a, b):

    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def subtract(a, b):

    return tuple(
        x - y
        for x, y in zip(a, b)
    )


def vector_length(vector):

    return math.sqrt(
        sum(
            value * value
            for value in vector
        )
    )


def main():

    # ---------------------------------------------------------
    # Load STEP
    # ---------------------------------------------------------

    reader = STEPControl_Reader()

    if reader.ReadFile(
        STEP_FILE
    ) != IFSelect_RetDone:

        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    shape = reader.OneShape()

    # ---------------------------------------------------------
    # Topology
    # ---------------------------------------------------------

    (
        face_map,
        edge_map,
        vertex_map,
    ) = build_topology_maps(shape)

    face_a = face_map.FindKey(
        FACE_A
    )

    face_b = face_map.FindKey(
        FACE_B
    )

    # ---------------------------------------------------------
    # Surface adaptors
    # ---------------------------------------------------------

    adaptor_a = BRepAdaptor_Surface(
        face_a,
        True,
    )

    adaptor_b = BRepAdaptor_Surface(
        face_b,
        True,
    )

    if adaptor_a.GetType() != GeomAbs_Plane:

        raise RuntimeError(
            f"Face {FACE_A} is not planar."
        )

    if adaptor_b.GetType() != GeomAbs_Plane:

        raise RuntimeError(
            f"Face {FACE_B} is not planar."
        )

    plane_a = adaptor_a.Plane()
    plane_b = adaptor_b.Plane()

    # ---------------------------------------------------------
    # Origins
    # ---------------------------------------------------------

    origin_a = plane_a.Location()

    origin_b = plane_b.Location()

    point_a = (
        origin_a.X(),
        origin_a.Y(),
        origin_a.Z(),
    )

    point_b = (
        origin_b.X(),
        origin_b.Y(),
        origin_b.Z(),
    )

    # ---------------------------------------------------------
    # Normals
    # ---------------------------------------------------------

    direction_a = plane_a.Axis().Direction()
    direction_b = plane_b.Axis().Direction()

    normal_a = normalize(
        (
            direction_a.X(),
            direction_a.Y(),
            direction_a.Z(),
        )
    )

    normal_b = normalize(
        (
            direction_b.X(),
            direction_b.Y(),
            direction_b.Z(),
        )
    )

    # ---------------------------------------------------------
    # Centers
    # ---------------------------------------------------------

    center_a = face_center(
        face_a
    )

    center_b = face_center(
        face_b
    )

    # ---------------------------------------------------------
    # Normal relationship
    # ---------------------------------------------------------

    normal_dot = dot(
        normal_a,
        normal_b,
    )

    angle = math.degrees(
        math.acos(
            max(
                -1.0,
                min(
                    1.0,
                    abs(normal_dot),
                ),
            )
        )
    )

    # ---------------------------------------------------------
    # Plane separation
    # ---------------------------------------------------------

    center_difference = subtract(
        center_b,
        center_a,
    )

    separation = abs(
        dot(
            center_difference,
            normal_a,
        )
    )

    # ---------------------------------------------------------
    # In-plane center distance
    # ---------------------------------------------------------

    normal_component = tuple(
        normal_a[i] * dot(
            center_difference,
            normal_a,
        )
        for i in range(3)
    )

    in_plane = subtract(
        center_difference,
        normal_component,
    )

    in_plane_distance = vector_length(
        in_plane
    )

    # ---------------------------------------------------------
    # Print
    # ---------------------------------------------------------

    print(
        "\nDOMINANT FACE PLANE ANALYSIS"
    )

    print(
        "----------------------------"
    )

    print(
        f"Face A : {FACE_A}"
    )

    print(
        f"Face B : {FACE_B}"
    )

    print(
        "\nFACE A"
    )

    print(
        "------"
    )

    print(
        f"Area   : "
        f"{face_area(face_a):.6f}"
    )

    print(
        f"Origin : "
        f"("
        f"{point_a[0]:.6f}, "
        f"{point_a[1]:.6f}, "
        f"{point_a[2]:.6f}"
        f")"
    )

    print(
        f"Normal : "
        f"("
        f"{normal_a[0]:.6f}, "
        f"{normal_a[1]:.6f}, "
        f"{normal_a[2]:.6f}"
        f")"
    )

    print(
        f"Center : "
        f"("
        f"{center_a[0]:.6f}, "
        f"{center_a[1]:.6f}, "
        f"{center_a[2]:.6f}"
        f")"
    )

    print(
        "\nFACE B"
    )

    print(
        "------"
    )

    print(
        f"Area   : "
        f"{face_area(face_b):.6f}"
    )

    print(
        f"Origin : "
        f"("
        f"{point_b[0]:.6f}, "
        f"{point_b[1]:.6f}, "
        f"{point_b[2]:.6f}"
        f")"
    )

    print(
        f"Normal : "
        f"("
        f"{normal_b[0]:.6f}, "
        f"{normal_b[1]:.6f}, "
        f"{normal_b[2]:.6f}"
        f")"
    )

    print(
        f"Center : "
        f"("
        f"{center_b[0]:.6f}, "
        f"{center_b[1]:.6f}, "
        f"{center_b[2]:.6f}"
        f")"
    )

    print(
        "\nRELATIONSHIP"
    )

    print(
        "------------"
    )

    print(
        f"Normal dot        : "
        f"{normal_dot:.6f}"
    )

    print(
        f"Normal angle     : "
        f"{angle:.6f} degrees"
    )

    print(
        f"Plane separation : "
        f"{separation:.6f}"
    )

    print(
        f"In-plane distance: "
        f"{in_plane_distance:.6f}"
    )

    if abs(abs(normal_dot) - 1.0) < 1e-6:

        print(
            "\nParallel planes : YES"
        )

    else:

        print(
            "\nParallel planes : NO"
        )

    if normal_dot < 0:

        print(
            "Opposing normals : YES"
        )

    else:

        print(
            "Opposing normals : NO"
        )

    # ---------------------------------------------------------
    # Cross product sanity check
    # ---------------------------------------------------------

    cross_product = cross(
        normal_a,
        normal_b,
    )

    print(
        "\nCross product"
    )

    print(
        "-------------"
    )

    print(
        f"("
        f"{cross_product[0]:.6f}, "
        f"{cross_product[1]:.6f}, "
        f"{cross_product[2]:.6f}"
        f")"
    )


if __name__ == "__main__":
    main()