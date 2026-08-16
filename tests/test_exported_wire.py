from pathlib import Path

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_WIRE
from OCC.Core.TopExp import TopExp_Explorer


STEP_FILE = (
    Path(__file__).resolve().parent.parent
    / "reports"
    / "Part3_parting_wire.step"
)


def main():

    reader = STEPControl_Reader()

    status = reader.ReadFile(str(STEP_FILE))

    if status != IFSelect_RetDone:
        raise RuntimeError("Exported STEP file could not be read.")

    reader.TransferRoots()
    shape = reader.OneShape()

    explorer = TopExp_Explorer(
        shape,
        TopAbs_WIRE,
    )

    wire_count = 0

    while explorer.More():
        wire_count += 1
        wire = explorer.Current()

        print(
            f"Wire {wire_count}: "
            f"closed={wire.Closed()}"
        )

        explorer.Next()

    print("\nEXPORTED WIRE TEST")
    print("------------------")
    print(f"File exists : {STEP_FILE.exists()}")
    print(f"Wires found : {wire_count}")


if __name__ == "__main__":
    main()