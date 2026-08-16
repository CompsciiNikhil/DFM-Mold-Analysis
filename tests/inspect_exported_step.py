from pathlib import Path

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import (
    TopAbs_COMPOUND,
    TopAbs_COMPSOLID,
    TopAbs_SOLID,
    TopAbs_SHELL,
    TopAbs_FACE,
    TopAbs_WIRE,
    TopAbs_EDGE,
    TopAbs_VERTEX,
)
from OCC.Core.TopExp import TopExp_Explorer


STEP_FILE = (
    Path(__file__).resolve().parent.parent
    / "reports"
    / "Part3_parting_wire.step"
)


SHAPE_TYPES = [
    (TopAbs_COMPOUND, "COMPOUND"),
    (TopAbs_COMPSOLID, "COMPSOLID"),
    (TopAbs_SOLID, "SOLID"),
    (TopAbs_SHELL, "SHELL"),
    (TopAbs_FACE, "FACE"),
    (TopAbs_WIRE, "WIRE"),
    (TopAbs_EDGE, "EDGE"),
    (TopAbs_VERTEX, "VERTEX"),
]


def main():

    reader = STEPControl_Reader()

    status = reader.ReadFile(str(STEP_FILE))

    if status != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()
    shape = reader.OneShape()

    print("\nEXPORTED STEP INSPECTION")
    print("------------------------")
    print(f"File exists : {STEP_FILE.exists()}")
    print(f"Shape null  : {shape.IsNull()}")
    print(f"Shape type  : {shape.ShapeType()}")

    print("\nShape counts:")

    for shape_type, name in SHAPE_TYPES:

        explorer = TopExp_Explorer(
            shape,
            shape_type,
        )

        count = 0

        while explorer.More():
            count += 1
            explorer.Next()

        print(f"{name:10s}: {count}")


if __name__ == "__main__":
    main()