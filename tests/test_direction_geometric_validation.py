from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer

from analysis.direction_evaluator import (
    collect_face_normals,
)

from analysis.direction_ranking import (
    rank_directions,
)

from analysis.undercut_detection import (
    evaluate_face_undercut,
)

from parting_line.directions import (
    fibonacci_directions,
)


# =========================================================
# CONFIGURATION
# =========================================================

STEP_FILE = (
    PROJECT_ROOT
    / "data"
    / "Part3.stp"
)

DIRECTION_COUNT = 500

TOP_K = 10

SAMPLES_U = 3
SAMPLES_V = 3

MINIMUM_DRAFT = 3.0

RAY_LENGTH = 100.0


# =========================================================
# LOAD STEP
# =========================================================

def load_shape():

    reader = STEPControl_Reader()

    status = reader.ReadFile(
        str(STEP_FILE)
    )

    if status != IFSelect_RetDone:

        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    return reader.OneShape()


# =========================================================
# COLLECT FACES
# =========================================================

def collect_faces(shape):

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    faces = []

    while explorer.More():

        faces.append(
            explorer.Current()
        )

        explorer.Next()

    return faces


# =========================================================
# MAIN
# =========================================================

def main():

    print()
    print(
        "DIRECTION GEOMETRIC VALIDATION"
    )
    print(
        "=============================="
    )

    shape = load_shape()

    faces = collect_faces(
        shape
    )

    print()
    print(
        f"Faces : {len(faces)}"
    )

    # -----------------------------------------------------
    # NORMAL COLLECTION
    # -----------------------------------------------------

    print()
    print(
        "Collecting face normals..."
    )

    normals = collect_face_normals(
        shape,
        SAMPLES_U,
        SAMPLES_V,
    )

    # -----------------------------------------------------
    # CANDIDATE GENERATION
    # -----------------------------------------------------

    directions = fibonacci_directions(
        DIRECTION_COUNT
    )

    # -----------------------------------------------------
    # NORMAL-BASED RANKING
    # -----------------------------------------------------

    ranked = rank_directions(
        normals,
        directions,
        top_k=TOP_K,
    )

    print()
    print(
        "TOP CANDIDATES"
    )
    print(
        "--------------"
    )

    for index, candidate in enumerate(
        ranked,
        start=1,
    ):

        direction = candidate[
            "direction"
        ]

        print(
            f"{index}. "
            f"Direction = "
            f"({direction[0]: .6f}, "
            f"{direction[1]: .6f}, "
            f"{direction[2]: .6f}) | "
            f"Score = "
            f"{candidate['score']:.6f} | "
            f"Normal undercut = "
            f"{candidate['undercut_ratio']:.4f}"
        )

    # -----------------------------------------------------
    # GEOMETRIC VALIDATION
    # -----------------------------------------------------

    print()
    print(
        "GEOMETRIC VALIDATION"
    )
    print(
        "--------------------"
    )

    for rank, candidate in enumerate(
        ranked,
        start=1,
    ):

        direction = np.asarray(
            candidate["direction"],
            dtype=float,
        )

        direction /= np.linalg.norm(
            direction
        )

        geometric_undercuts = []

        opposite_faces = 0

        tested_faces = 0

        for face_id, face in enumerate(
            faces,
            start=1,
        ):

            # ---------------------------------------------
            # Determine whether this face is opposite-facing
            # ---------------------------------------------

            from analysis.dfm_face_analysis import (
                analyze_face,
            )

            face_result = analyze_face(
                face,
                direction,
                minimum_draft=MINIMUM_DRAFT,
                samples_u=SAMPLES_U,
                samples_v=SAMPLES_V,
            )

            if not face_result.get(
                "opposite_facing",
                False,
            ):
                continue

            opposite_faces += 1

            # ---------------------------------------------
            # Geometric undercut test
            # ---------------------------------------------

            result = evaluate_face_undercut(
                face,
                shape,
                face_result,
                direction,
                samples_u=SAMPLES_U,
                samples_v=SAMPLES_V,
                ray_length=RAY_LENGTH,
            )

            tested_faces += 1

            if result.get(
                "geometric_undercut",
                False,
            ):

                geometric_undercuts.append(
                    face_id
                )

        geometric_ratio = (
            len(geometric_undercuts)
            / tested_faces
            if tested_faces > 0
            else 0.0
        )

        print()
        print(
            f"RANK {rank}"
        )
        print(
            "------"
        )

        print(
            f"Direction          : "
            f"[{direction[0]:.6f}, "
            f"{direction[1]:.6f}, "
            f"{direction[2]:.6f}]"
        )

        print(
            f"Normal score       : "
            f"{candidate['score']:.6f}"
        )

        print(
            f"Normal undercut    : "
            f"{candidate['undercut_ratio']:.4f}"
        )

        print(
            f"Opposite faces     : "
            f"{opposite_faces}"
        )

        print(
            f"Geometric undercuts: "
            f"{len(geometric_undercuts)}"
        )

        print(
            f"Geometric ratio    : "
            f"{geometric_ratio:.4f}"
        )

        print(
            f"Undercut faces     : "
            f"{geometric_undercuts}"
        )


if __name__ == "__main__":
    main()