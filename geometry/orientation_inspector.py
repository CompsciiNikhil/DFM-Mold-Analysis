from pathlib import Path

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE, TopAbs_REVERSED
from OCC.Core.TopExp import TopExp_Explorer


STEP_FILE = Path(__file__).resolve().parent.parent / "data" / "Part3.stp"


def main():
    reader = STEPControl_Reader()

    if reader.ReadFile(str(STEP_FILE)) != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()
    shape = reader.OneShape()

    explorer = TopExp_Explorer(shape, TopAbs_FACE)

    forward = 0
    reversed_faces = 0
    total = 0

    while explorer.More():
        face = explorer.Current()
        total += 1

        if face.Orientation() == TopAbs_REVERSED:
            reversed_faces += 1
        else:
            forward += 1

        explorer.Next()

    print("\nFACE ORIENTATION")
    print("----------------")
    print(f"Total faces : {total}")
    print(f"Forward     : {forward}")
    print(f"Reversed    : {reversed_faces}")


if __name__ == "__main__":
    main()