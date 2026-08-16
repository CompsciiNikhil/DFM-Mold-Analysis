import numpy as np

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone

from analysis.direction_evaluator import collect_face_normals
from analysis.undercut_analysis import evaluate_undercuts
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
        result = evaluate_undercuts(normals, direction)
        results.append(result)

    best_index = min(
        range(len(results)),
        key=lambda i: results[i]["undercut_ratio"]
    )

    best_direction = directions[best_index]
    best_result = results[best_index]

    print("\nUNDERCUT ANALYSIS")
    print("-----------------")
    print(f"Directions tested : {len(directions)}")
    print(f"Best direction    : {best_direction}")
    print(f"Undercut samples  : {best_result['undercut_samples']}")
    print(f"Total samples     : {best_result['total_samples']}")
    print(f"Undercut ratio    : {best_result['undercut_ratio']:.6f}")


if __name__ == "__main__":
    main()