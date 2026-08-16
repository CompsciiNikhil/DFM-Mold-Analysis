import numpy as np

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer

from analysis.direction_analysis import analyze_face_normals


STEP_FILE = "data/Part3.stp"


def main():
    reader = STEPControl_Reader()

    if reader.ReadFile(STEP_FILE) != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()
    shape = reader.OneShape()

    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    explorer.Next()
    face = explorer.Current()

    direction = np.array([0.0, 0.0, 1.0])

    result = analyze_face_normals(face, direction)

    print("\nDIRECTION ANALYSIS TEST")
    print("-----------------------")
    print(f"Direction : {direction}")
    print(f"Result    : {result}")


if __name__ == "__main__":
    main()