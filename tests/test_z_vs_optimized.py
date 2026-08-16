import numpy as np

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer

from geometry.normal_sampler import sample_face_normals

from analysis.parting_edges import (
    classify_face_normals,
    find_candidate_parting_edges,
)


STEP_FILE = "data/Part3.stp"

OPTIMIZED_DIRECTION = np.array([
    -0.16639158,
    -0.09419524,
    0.98155035,
])

Z_DIRECTION = np.array([
    0.0,
    0.0,
    1.0,
])


def collect_normals(shape):

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    all_normals = []

    while explorer.More():

        face = explorer.Current()

        normals = sample_face_normals(
            face,
            3,
            3,
        )

        all_normals.extend(normals)

        explorer.Next()

    return all_normals


def calculate_metrics(normals, direction):

    direction = np.asarray(
        direction,
        dtype=float,
    )

    direction /= np.linalg.norm(direction)

    dots = []

    for _, _, normal in normals:

        n = np.array([
            normal.X(),
            normal.Y(),
            normal.Z(),
        ])

        n /= np.linalg.norm(n)

        dots.append(
            float(np.dot(n, direction))
        )

    dots = np.asarray(dots)

    mean_dot = float(np.mean(dots))
    mean_abs_dot = float(np.mean(np.abs(dots)))

    undercut_ratio = float(
        np.mean(dots < 0.0)
    )

    accessibility = 1.0 - undercut_ratio

    return {
        "mean_dot": mean_dot,
        "mean_abs_dot": mean_abs_dot,
        "undercut_ratio": undercut_ratio,
        "accessibility": accessibility,
    }


def main():

    reader = STEPControl_Reader()

    if reader.ReadFile(STEP_FILE) != IFSelect_RetDone:
        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    shape = reader.OneShape()

    print("Collecting face normals...")

    normals = collect_normals(shape)

    print(
        f"Normal samples: {len(normals)}"
    )

    optimized = calculate_metrics(
        normals,
        OPTIMIZED_DIRECTION,
    )

    pure_z = calculate_metrics(
        normals,
        Z_DIRECTION,
    )

    print("\nDIRECTION COMPARISON")
    print("--------------------")

    print("\nOptimized direction")
    print("-------------------")
    print(
        f"Direction       : "
        f"{OPTIMIZED_DIRECTION}"
    )
    print(
        f"Mean |dot|      : "
        f"{optimized['mean_abs_dot']:.6f}"
    )
    print(
        f"Mean dot        : "
        f"{optimized['mean_dot']:.6f}"
    )
    print(
        f"Undercut ratio  : "
        f"{optimized['undercut_ratio']:.6f}"
    )
    print(
        f"Accessibility   : "
        f"{optimized['accessibility']:.6f}"
    )

    print("\nPure Z direction")
    print("----------------")
    print(
        f"Direction       : "
        f"{Z_DIRECTION}"
    )
    print(
        f"Mean |dot|      : "
        f"{pure_z['mean_abs_dot']:.6f}"
    )
    print(
        f"Mean dot        : "
        f"{pure_z['mean_dot']:.6f}"
    )
    print(
        f"Undercut ratio  : "
        f"{pure_z['undercut_ratio']:.6f}"
    )
    print(
        f"Accessibility   : "
        f"{pure_z['accessibility']:.6f}"
    )

    print("\nDIFFERENCE")
    print("----------")
    print(
        f"Mean |dot|      : "
        f"{optimized['mean_abs_dot'] - pure_z['mean_abs_dot']:+.6f}"
    )
    print(
        f"Undercut ratio  : "
        f"{optimized['undercut_ratio'] - pure_z['undercut_ratio']:+.6f}"
    )
    print(
        f"Accessibility   : "
        f"{optimized['accessibility'] - pure_z['accessibility']:+.6f}"
    )


if __name__ == "__main__":
    main()