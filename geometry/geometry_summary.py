from collections import Counter
from pathlib import Path

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import (
    TopAbs_SOLID,
    TopAbs_FACE,
    TopAbs_EDGE,
    TopAbs_VERTEX,
)
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
from OCC.Core.GeomAbs import (
    GeomAbs_Plane,
    GeomAbs_Cylinder,
    GeomAbs_Cone,
    GeomAbs_Sphere,
    GeomAbs_Torus,
    GeomAbs_BSplineSurface,
)
from OCC.Core.Bnd import Bnd_Box
from OCC.Core.BRepBndLib import brepbndlib


STEP_FILE = Path(__file__).resolve().parent.parent / "data" / "Part3.stp"


SURFACE_NAMES = {
    GeomAbs_Plane: "Plane",
    GeomAbs_Cylinder: "Cylinder",
    GeomAbs_Cone: "Cone",
    GeomAbs_Sphere: "Sphere",
    GeomAbs_Torus: "Torus",
    GeomAbs_BSplineSurface: "BSpline",
}


def count_shapes(shape, shape_type):
    explorer = TopExp_Explorer(shape, shape_type)
    count = 0

    while explorer.More():
        count += 1
        explorer.Next()

    return count


def load_step():
    reader = STEPControl_Reader()

    if reader.ReadFile(str(STEP_FILE)) != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()

    shape = reader.OneShape()

    if shape.IsNull():
        raise RuntimeError("STEP file produced a null shape.")

    return shape


def get_surface_statistics(shape):
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    statistics = Counter()

    while explorer.More():

        face = explorer.Current()

        surface = BRepAdaptor_Surface(face, True)
        surface_type = surface.GetType()

        name = SURFACE_NAMES.get(surface_type, "Other")
        statistics[name] += 1

        explorer.Next()

    return statistics


def get_bounding_box(shape):
    box = Bnd_Box()
    brepbndlib.Add(shape, box)

    return box.Get()


def main():
    shape = load_step()

    print("\nGEOMETRY SUMMARY")
    print("-----------------")

    print(f"Solids   : {count_shapes(shape, TopAbs_SOLID)}")
    print(f"Faces    : {count_shapes(shape, TopAbs_FACE)}")
    print(f"Edges    : {count_shapes(shape, TopAbs_EDGE)}")
    print(f"Vertices : {count_shapes(shape, TopAbs_VERTEX)}")

    xmin, ymin, zmin, xmax, ymax, zmax = get_bounding_box(shape)

    print("\nBounding Box")
    print(f"X : {xmin:.3f} to {xmax:.3f}")
    print(f"Y : {ymin:.3f} to {ymax:.3f}")
    print(f"Z : {zmin:.3f} to {zmax:.3f}")

    print("\nSurface Types")

    for name, count in get_surface_statistics(shape).most_common():
        print(f"{name:12s}: {count}")


if __name__ == "__main__":
    main()