import numpy as np

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone

from analysis.direction_evaluator import collect_face_normals
from analysis.mold_direction_score import score_direction
from parting_line.directions import fibonacci_directions


STEP_FILE = "data/Part3.stp"


def main():
    reader = STEPControl_Reader()

    if reader.ReadFile(STEP_FILE) != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()
    shape = reader.OneShape()

    print("Collecting face normals...")
    normals = collect_face_normals(shape, 3, 3)

    directions = fibonacci_directions(500)

    results = []

    for direction in directions:
        result = score_direction(normals, direction)

        results.append({
            "direction": direction,
            **result,
        })

    best = max(results, key=lambda x: x["score"])

    print("\nMOLD DIRECTION SCORE")
    print("--------------------")
    print(f"Directions tested : {len(results)}")
    print(f"Best direction    : {best['direction']}")
    print(f"Score             : {best['score']:.6f}")
    print(f"Mean |dot|        : {best['mean_abs_dot']:.6f}")
    print(f"Undercut ratio    : {best['undercut_ratio']:.6f}")


if __name__ == "__main__":
    main()