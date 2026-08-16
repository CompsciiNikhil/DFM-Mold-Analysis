from pathlib import Path

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE, TopAbs_REVERSED
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
from OCC.Core.gp import gp_Vec


STEP_FILE = Path(__file__).resolve().parent.parent / "data" / "Part3.stp"


def main():
    reader = STEPControl_Reader()

    if reader.ReadFile(str(STEP_FILE)) != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()
    shape = reader.OneShape()

    explorer = TopExp_Explorer(shape, TopAbs_FACE)

    face_id = 0

    print("\nLOCAL NORMAL SAMPLE")
    print("-------------------")

    while explorer.More() and face_id < 20:

        face = explorer.Current()
        face_id += 1

        surface = BRepAdaptor_Surface(face, True)

        u_min = surface.FirstUParameter()
        u_max = surface.LastUParameter()
        v_min = surface.FirstVParameter()
        v_max = surface.LastVParameter()

        u = (u_min + u_max) / 2.0
        v = (v_min + v_max) / 2.0

        point = surface.Value(u, v)

        du = gp_Vec()
        dv = gp_Vec()

        surface.D1(u, v, point, du, dv)

        normal = du.Crossed(dv)

        if normal.Magnitude() > 1e-12:
            normal.Normalize()

            if face.Orientation() == TopAbs_REVERSED:
                normal.Reverse()

            print(
                f"Face {face_id:3d} | "
                f"Normal: "
                f"({normal.X(): .4f}, "
                f"{normal.Y(): .4f}, "
                f"{normal.Z(): .4f})"
            )
        else:
            print(f"Face {face_id:3d} | Normal undefined")

        explorer.Next()


if __name__ == "__main__":
    main()