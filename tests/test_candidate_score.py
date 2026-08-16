import numpy as np

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer

from geometry.normal_sampler import sample_face_normals
from analysis.direction_evaluator import collect_face_normals
from analysis.accessibility import face_accessibility
from analysis.candidate_score import score_candidate
from parting_line.directions import fibonacci_directions


STEP_FILE = "data/Part3.stp"


def main():
    reader = STEPControl_Reader()

    if reader.ReadFile(STEP_FILE) != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()
    shape = reader.OneShape()

    normals = collect_face_normals(shape, 3, 3)

    # Store face normals separately for accessibility.
    explorer = TopExp_Explorer(shape, TopAbs_FACE)

    face_normals = []

    while explorer.More():
        face = explorer.Current()
        face_normals.append(sample_face_normals(face, 3, 3))
        explorer.Next()

    directions = fibonacci_directions(500)

    results = []

    for direction in directions:

        direction = np.asarray(direction)

        dots = normals @ direction

        mean_abs_dot = float(np.mean(np.abs(dots)))
        undercut_ratio = float(np.mean(dots < 0.0))

        accessibility_values = [
            face_accessibility(samples, direction)
            for samples in face_normals
        ]

        accessibility = float(
            np.mean(accessibility_values)
        )

        score = score_candidate(
            mean_abs_dot,
            undercut_ratio,
            accessibility,
        )

        results.append({
            "direction": direction,
            "score": score,
            "mean_abs_dot": mean_abs_dot,
            "undercut_ratio": undercut_ratio,
            "accessibility": accessibility,
        })

    results.sort(
        key=lambda x: x["score"],
        reverse=True,
    )

    print("\nTOP 10 CANDIDATE DIRECTIONS")
    print("--------------------------")

    for i, result in enumerate(results[:10], start=1):

        d = result["direction"]

        print(
            f"{i:2d}. "
            f"Direction=({d[0]: .4f}, "
            f"{d[1]: .4f}, "
            f"{d[2]: .4f}) | "
            f"Score={result['score']:.6f} | "
            f"Undercut={result['undercut_ratio']:.4f} | "
            f"Access={result['accessibility']:.4f}"
        )


if __name__ == "__main__":
    main()