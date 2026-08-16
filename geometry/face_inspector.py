from pathlib import Path

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRepGProp import brepgprop_SurfaceProperties
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepAdaptor import BRepAdaptor_Surface


STEP_FILE = Path(__file__).resolve().parent.parent / "data" / "Part3.stp"


def main():
    reader = STEPControl_Reader()

    if reader.ReadFile(str(STEP_FILE)) != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()
    shape = reader.OneShape()

    explorer = TopExp_Explorer(shape, TopAbs_FACE)

    face_id = 0

    print("\nFACE INSPECTION")
    print("----------------")

    while explorer.More():
        face = explorer.Current()
        face_id += 1

        props = GProp_GProps()
        brepgprop_SurfaceProperties(face, props)

        area = props.Mass()
        center = props.CentreOfMass()

        surface = BRepAdaptor_Surface(face, True)

        print(
            f"Face {face_id:3d} | "
            f"Type: {surface.GetType():2d} | "
            f"Area: {area:10.3f} | "
            f"Centroid: "
            f"({center.X():8.3f}, "
            f"{center.Y():8.3f}, "
            f"{center.Z():8.3f})"
        )

        explorer.Next()


if __name__ == "__main__":
    main()