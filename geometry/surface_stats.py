from pathlib import Path
from collections import Counter

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.GeomAbs import (
    GeomAbs_Plane,
    GeomAbs_Cylinder,
    GeomAbs_Cone,
    GeomAbs_Sphere,
    GeomAbs_Torus,
    GeomAbs_BSplineSurface,
    GeomAbs_BezierSurface,
    GeomAbs_SurfaceOfExtrusion,
    GeomAbs_SurfaceOfRevolution,
    GeomAbs_OtherSurface,
)
from OCC.Core.BRepAdaptor import BRepAdaptor_Surface


STEP_FILE = Path(__file__).resolve().parent.parent / "data" / "Part3.stp"


SURFACE_NAMES = {
    GeomAbs_Plane: "Plane",
    GeomAbs_Cylinder: "Cylinder",
    GeomAbs_Cone: "Cone",
    GeomAbs_Sphere: "Sphere",
    GeomAbs_Torus: "Torus",
    GeomAbs_BSplineSurface: "BSpline",
    GeomAbs_BezierSurface: "Bezier",
    GeomAbs_SurfaceOfExtrusion: "Extrusion",
    GeomAbs_SurfaceOfRevolution: "Revolution",
    GeomAbs_OtherSurface: "Other",
}


def main():
    reader = STEPControl_Reader()

    status = reader.ReadFile(str(STEP_FILE))

    if status != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()
    shape = reader.OneShape()

    explorer = TopExp_Explorer(shape, TopAbs_FACE)

    statistics = Counter()

    while explorer.More():
        face = explorer.Current()
        surface = BRepAdaptor_Surface(face, True)
        surface_type = surface.GetType()

        statistics[SURFACE_NAMES.get(surface_type, "Unknown")] += 1

        explorer.Next()

    print("\nSURFACE TYPE STATISTICS")
    print("-----------------------")

    for name, count in statistics.most_common():
        print(f"{name:20s}: {count}")


if __name__ == "__main__":
    main()