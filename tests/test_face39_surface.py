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
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
from OCC.Core.GeomAbs import (
    GeomAbs_Plane,
    GeomAbs_Cylinder,
    GeomAbs_Cone,
    GeomAbs_Sphere,
    GeomAbs_Torus,
)


STEP_FILE = "data/Part3.stp"
TARGET_FACE = 39


def surface_name(surface_type):

    names = {
        GeomAbs_Plane: "PLANE",
        GeomAbs_Cylinder: "CYLINDER",
        GeomAbs_Cone: "CONE",
        GeomAbs_Sphere: "SPHERE",
        GeomAbs_Torus: "TORUS",
    }

    return names.get(
        surface_type,
        f"OTHER ({surface_type})",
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
    # Find target face
    # ---------------------------------------------------------

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    face_id = 0
    target_face = None

    while explorer.More():

        face = explorer.Current()

        face_id += 1

        if face_id == TARGET_FACE:

            target_face = face
            break

        explorer.Next()

    if target_face is None:

        raise RuntimeError(
            f"Face {TARGET_FACE} not found."
        )

    # ---------------------------------------------------------
    # Surface adaptor
    # ---------------------------------------------------------

    adaptor = BRepAdaptor_Surface(
        target_face
    )

    surface_type = adaptor.GetType()

    print(
        "\nFACE 39 SURFACE ANALYSIS"
    )

    print(
        "------------------------"
    )

    print(
        f"Face ID      : "
        f"{TARGET_FACE}"
    )

    print(
        f"Surface type : "
        f"{surface_name(surface_type)}"
    )

    print(
        f"Type code    : "
        f"{surface_type}"
    )

    # ---------------------------------------------------------
    # Surface parameters
    # ---------------------------------------------------------

    u_min = adaptor.FirstUParameter()
    u_max = adaptor.LastUParameter()

    v_min = adaptor.FirstVParameter()
    v_max = adaptor.LastVParameter()

    print(
        "\nPARAMETER RANGE"
    )

    print(
        "---------------"
    )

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

    # ---------------------------------------------------------
    # Sample surface points
    # ---------------------------------------------------------

    print(
        "\nSURFACE SAMPLES"
    )

    print(
        "---------------"
    )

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

                point = adaptor.Value(
                    u,
                    v,
                )

                print(
                    f"U={u: .6f}, "
                    f"V={v: .6f} -> "
                    f"("
                    f"{point.X(): .6f}, "
                    f"{point.Y(): .6f}, "
                    f"{point.Z(): .6f}"
                    f")"
                )

            except Exception as exc:

                print(
                    f"U={u: .6f}, "
                    f"V={v: .6f} -> "
                    f"ERROR: {exc}"
                )

    # ---------------------------------------------------------
    # Surface-specific information
    # ---------------------------------------------------------

    print(
        "\nSURFACE DETAILS"
    )

    print(
        "---------------"
    )

    if surface_type == GeomAbs_Plane:

        plane = adaptor.Plane()

        location = plane.Location()

        normal = plane.Axis().Direction()

        print(
            "Plane detected."
        )

        print(
            f"Origin : "
            f"("
            f"{location.X():.6f}, "
            f"{location.Y():.6f}, "
            f"{location.Z():.6f}"
            f")"
        )

        print(
            f"Normal : "
            f"("
            f"{normal.X():.6f}, "
            f"{normal.Y():.6f}, "
            f"{normal.Z():.6f}"
            f")"
        )

    elif surface_type == GeomAbs_Cylinder:

        cylinder = adaptor.Cylinder()

        location = cylinder.Location()

        axis = cylinder.Axis().Direction()

        print(
            "Cylinder detected."
        )

        print(
            f"Radius : "
            f"{cylinder.Radius():.6f}"
        )

        print(
            f"Axis origin : "
            f"("
            f"{location.X():.6f}, "
            f"{location.Y():.6f}, "
            f"{location.Z():.6f}"
            f")"
        )

        print(
            f"Axis direction : "
            f"("
            f"{axis.X():.6f}, "
            f"{axis.Y():.6f}, "
            f"{axis.Z():.6f}"
            f")"
        )

    elif surface_type == GeomAbs_Cone:

        cone = adaptor.Cone()

        location = cone.Location()

        axis = cone.Axis().Direction()

        print(
            "Cone detected."
        )

        print(
            f"Semi-angle : "
            f"{cone.SemiAngle():.6f}"
        )

        print(
            f"Reference origin : "
            f"("
            f"{location.X():.6f}, "
            f"{location.Y():.6f}, "
            f"{location.Z():.6f}"
            f")"
        )

        print(
            f"Axis direction : "
            f"("
            f"{axis.X():.6f}, "
            f"{axis.Y():.6f}, "
            f"{axis.Z():.6f}"
            f")"
        )

    elif surface_type == GeomAbs_Sphere:

        sphere = adaptor.Sphere()

        location = sphere.Location()

        print(
            "Sphere detected."
        )

        print(
            f"Radius : "
            f"{sphere.Radius():.6f}"
        )

        print(
            f"Center : "
            f"("
            f"{location.X():.6f}, "
            f"{location.Y():.6f}, "
            f"{location.Z():.6f}"
            f")"
        )

    elif surface_type == GeomAbs_Torus:

        torus = adaptor.Torus()

        location = torus.Location()

        print(
            "Torus detected."
        )

        print(
            f"Major radius : "
            f"{torus.MajorRadius():.6f}"
        )

        print(
            f"Minor radius : "
            f"{torus.MinorRadius():.6f}"
        )

        print(
            f"Center : "
            f"("
            f"{location.X():.6f}, "
            f"{location.Y():.6f}, "
            f"{location.Z():.6f}"
            f")"
        )

    else:

        print(
            "No additional surface-specific "
            "diagnostics implemented."
        )


if __name__ == "__main__":
    main()