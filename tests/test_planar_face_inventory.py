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
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer

from geometry.topology import build_topology_maps


STEP_FILE = "data/Part3.stp"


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


def normalize(v):

    length = math.sqrt(
        sum(x * x for x in v)
    )

    if length == 0:
        return v

    return tuple(
        x / length
        for x in v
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

    face_map, edge_map, vertex_map = (
        build_topology_maps(shape)
    )

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    planar_faces = []

    face_id = 0

    while explorer.More():

        face = explorer.Current()

        face_id += 1

        adaptor = BRepAdaptor_Surface(
            face,
            True,
        )

        if adaptor.GetType() == GeomAbs_Plane:

            plane = adaptor.Plane()

            location = plane.Location()
            direction = plane.Axis().Direction()

            origin = (
                location.X(),
                location.Y(),
                location.Z(),
            )

            normal = normalize(
                (
                    direction.X(),
                    direction.Y(),
                    direction.Z(),
                )
            )

            center = face_center(face)
            area = face_area(face)

            planar_faces.append({
                "id": face_id,
                "area": area,
                "origin": origin,
                "normal": normal,
                "center": center,
            })

        explorer.Next()

    print(
        "\nPLANAR FACE INVENTORY"
    )

    print(
        "---------------------"
    )

    print(
        f"Total faces  : {face_id}"
    )

    print(
        f"Planar faces : {len(planar_faces)}"
    )

    # ---------------------------------------------------------
    # Sort by Z of center
    # ---------------------------------------------------------

    planar_faces.sort(
        key=lambda f: f["center"][2]
    )

    print(
        "\nPLANAR FACES"
    )

    print(
        "------------"
    )

    for face in planar_faces:

        fid = face["id"]
        area = face["area"]
        center = face["center"]
        normal = face["normal"]

        print(
            f"Face {fid:3d} | "
            f"Area={area:9.4f} | "
            f"Center=("
            f"{center[0]:8.3f}, "
            f"{center[1]:8.3f}, "
            f"{center[2]:8.3f}) | "
            f"Normal=("
            f"{normal[0]:5.1f}, "
            f"{normal[1]:5.1f}, "
            f"{normal[2]:5.1f})"
        )

    # ---------------------------------------------------------
    # Group horizontal planar faces by Z
    # ---------------------------------------------------------

    horizontal = []

    for face in planar_faces:

        normal = face["normal"]

        if abs(
            abs(normal[2]) - 1.0
        ) < 1e-6:

            horizontal.append(face)

    z_groups = {}

    tolerance = 1e-5

    for face in horizontal:

        z = face["center"][2]

        matched = None

        for existing_z in z_groups:

            if abs(
                existing_z - z
            ) <= tolerance:

                matched = existing_z
                break

        if matched is None:

            z_groups[z] = [face]

        else:

            z_groups[matched].append(face)

    print(
        "\nHORIZONTAL PLANAR GROUPS"
    )

    print(
        "------------------------"
    )

    for z in sorted(
        z_groups,
        reverse=True,
    ):

        faces = z_groups[z]

        print(
            f"\nZ = {z:.6f}"
        )

        print(
            f"Faces = {len(faces)}"
        )

        for face in faces:

            print(
                f"  Face {face['id']:3d} | "
                f"Area={face['area']:.6f} | "
                f"Normal=("
                f"{face['normal'][0]:.1f}, "
                f"{face['normal'][1]:.1f}, "
                f"{face['normal'][2]:.1f}) | "
                f"Center=("
                f"{face['center'][0]:.3f}, "
                f"{face['center'][1]:.3f}, "
                f"{face['center'][2]:.3f})"
            )

    # ---------------------------------------------------------
    # Find opposing equal-area pairs
    # on the same horizontal plane
    # ---------------------------------------------------------

    print(
        "\nOPPOSING EQUAL-AREA PAIRS"
    )

    print(
        "-------------------------"
    )

    found = 0

    for z in sorted(
        z_groups,
        reverse=True,
    ):

        faces = z_groups[z]

        for i in range(
            len(faces)
        ):

            for j in range(
                i + 1,
                len(faces)
            ):

                a = faces[i]
                b = faces[j]

                normal_dot = sum(
                    a["normal"][k]
                    * b["normal"][k]
                    for k in range(3)
                )

                area_difference = abs(
                    a["area"] - b["area"]
                )

                if (
                    normal_dot < -0.999999
                    and area_difference < 1e-4
                ):

                    dx = (
                        b["center"][0]
                        - a["center"][0]
                    )

                    dy = (
                        b["center"][1]
                        - a["center"][1]
                    )

                    distance = math.sqrt(
                        dx * dx +
                        dy * dy
                    )

                    found += 1

                    print(
                        f"Pair {found}: "
                        f"Faces "
                        f"{a['id']} / {b['id']} | "
                        f"Z={z:.6f} | "
                        f"Area={a['area']:.6f} | "
                        f"XY distance="
                        f"{distance:.6f}"
                    )

    print(
        "\nTOTAL MATCHING PAIRS"
    )

    print(
        "---------------------"
    )

    print(found)


if __name__ == "__main__":
    main()