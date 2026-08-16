from pathlib import Path

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_SOLID, TopAbs_FACE, TopAbs_EDGE, TopAbs_VERTEX
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.Bnd import Bnd_Box
from OCC.Core.BRepBndLib import brepbndlib_Add


STEP_FILE = Path(__file__).resolve().parent.parent / "data" / "Part3.stp"


def count_shapes(shape, shape_type):
    explorer = TopExp_Explorer(shape, shape_type)
    count = 0

    while explorer.More():
        count += 1
        explorer.Next()

    return count


def main():
    print(f"Loading: {STEP_FILE}")

    reader = STEPControl_Reader()
    status = reader.ReadFile(str(STEP_FILE))

    if status != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()
    shape = reader.OneShape()

    if shape.IsNull():
        raise RuntimeError("STEP file produced a null shape.")

    solids = count_shapes(shape, TopAbs_SOLID)
    faces = count_shapes(shape, TopAbs_FACE)
    edges = count_shapes(shape, TopAbs_EDGE)
    vertices = count_shapes(shape, TopAbs_VERTEX)

    box = Bnd_Box()
    brepbndlib_Add(shape, box)

    xmin, ymin, zmin, xmax, ymax, zmax = box.Get()

    print("\nSTEP INSPECTION")
    print("----------------")
    print(f"Valid shape : YES")
    print(f"Solids      : {solids}")
    print(f"Faces       : {faces}")
    print(f"Edges       : {edges}")
    print(f"Vertices    : {vertices}")

    print("\nBounding Box")
    print(f"X : {xmin:.3f} to {xmax:.3f}")
    print(f"Y : {ymin:.3f} to {ymax:.3f}")
    print(f"Z : {zmin:.3f} to {zmax:.3f}")


if __name__ == "__main__":
    main()