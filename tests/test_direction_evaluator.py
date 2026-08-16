import numpy as np

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone

from geometry.normal_sampler import sample_face_normals
from analysis.direction_evaluator import (
    collect_face_normals,
    evaluate_direction,
)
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

    print(f"Normal samples: {len(normals)}")

    directions = fibonacci_directions(500)

    results = []

    for direction in directions:
        result = evaluate_direction(normals, direction)
        results.append(result)

    best_index = max(
        range(len(results)),
        key=lambda i: results[i]["mean_abs_dot"]
    )

    best_direction = directions[best_index]
    best_result = results[best_index]

    print("\nDIRECTION EVALUATION")
    print("--------------------")
    print(f"Directions tested : {len(directions)}")
    print(f"Best direction    : {best_direction}")
    print(f"Mean |dot|        : {best_result['mean_abs_dot']:.6f}")
    print(f"Mean dot          : {best_result['mean_dot']:.6f}")
    print(f"Min dot           : {best_result['min_dot']:.6f}")
    print(f"Max dot           : {best_result['max_dot']:.6f}")


if __name__ == "__main__":
    main()