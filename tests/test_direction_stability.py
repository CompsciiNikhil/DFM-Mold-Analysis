import numpy as np

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone

from analysis.direction_evaluator import collect_face_normals
from analysis.direction_stability import stability_score


STEP_FILE = "data/Part3.stp"


def main():
    reader = STEPControl_Reader()

    if reader.ReadFile(STEP_FILE) != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()
    shape = reader.OneShape()

    print("Collecting 3x3 normals...")
    normals_3x3 = collect_face_normals(shape, 3, 3)

    print("Collecting 5x5 normals...")
    normals_5x5 = collect_face_normals(shape, 5, 5)

    direction = np.array([
        -0.0828395,
        -0.23046092,
        0.96954906,
    ])

    result = stability_score(
        normals_3x3,
        normals_5x5,
        direction,
    )

    print("\nDIRECTION STABILITY")
    print("-------------------")
    print(f"3x3 samples : {len(normals_3x3)}")
    print(f"5x5 samples : {len(normals_5x5)}")
    print(f"3x3 score   : {result['score_3x3']:.6f}")
    print(f"5x5 score   : {result['score_5x5']:.6f}")
    print(f"Difference  : {result['difference']:.6f}")


if __name__ == "__main__":
    main()