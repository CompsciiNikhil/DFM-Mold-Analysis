from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer

from analysis.dfm_face_analysis import analyze_face
from geometry.normal_sampler import sample_face_normals


STEP_FILE = (
    PROJECT_ROOT
    / "data"
    / "Part3.stp"
)

MOLD_DIRECTION = np.array(
    [0.0, 0.0, 1.0],
    dtype=float,
)

MINIMUM_DRAFT = 3.0

SAMPLES_U = 3
SAMPLES_V = 3


def normal_to_array(normal):
    return np.array(
        [
            normal.X(),
            normal.Y(),
            normal.Z(),
        ],
        dtype=float,
    )


def main():

    # -----------------------------------------------------
    # LOAD STEP
    # -----------------------------------------------------

    reader = STEPControl_Reader()

    status = reader.ReadFile(
        str(STEP_FILE)
    )

    if status != IFSelect_RetDone:
        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    shape = reader.OneShape()

    # -----------------------------------------------------
    # COLLECT FACES
    # -----------------------------------------------------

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

    # -----------------------------------------------------
    # IDENTIFY OPPOSITE-FACING CANDIDATES
    # -----------------------------------------------------

    candidates = []

    for face_id, face in enumerate(
        faces,
        start=1,
    ):

        result = analyze_face(
            face,
            MOLD_DIRECTION,
            minimum_draft=MINIMUM_DRAFT,
            samples_u=SAMPLES_U,
            samples_v=SAMPLES_V,
        )

        if result.get(
            "opposite_facing",
            False,
        ):

            candidates.append(
                face_id
            )

    # -----------------------------------------------------
    # DIAGNOSTIC
    # -----------------------------------------------------

    print()
    print(
        "UNDERCUT CANDIDATE ORIENTATION DIAGNOSTIC"
    )
    print(
        "========================================="
    )

    print()
    print(
        f"Total faces : {len(faces)}"
    )

    print(
        f"Candidates  : {len(candidates)}"
    )

    print(
        f"Mold direction : "
        f"{MOLD_DIRECTION.tolist()}"
    )

    print()

    for face_id in candidates:

        face = faces[
            face_id - 1
        ]

        result = analyze_face(
            face,
            MOLD_DIRECTION,
            minimum_draft=MINIMUM_DRAFT,
            samples_u=SAMPLES_U,
            samples_v=SAMPLES_V,
        )

        normals = sample_face_normals(
            face,
            SAMPLES_U,
            SAMPLES_V,
        )

        dots = []

        for _, _, normal in normals:

            vector = normal_to_array(
                normal
            )

            magnitude = np.linalg.norm(
                vector
            )

            if magnitude < 1e-12:
                continue

            vector /= magnitude

            dots.append(
                float(
                    np.dot(
                        vector,
                        MOLD_DIRECTION,
                    )
                )
            )

        if dots:

            min_dot = min(dots)
            mean_dot = sum(dots) / len(dots)
            max_dot = max(dots)

        else:

            min_dot = 0.0
            mean_dot = 0.0
            max_dot = 0.0

        draft = result.get(
            "draft",
            {},
        )

        mean_draft = draft.get(
            "mean_draft"
        )

        min_draft = draft.get(
            "min_draft"
        )

        max_draft = draft.get(
            "max_draft"
        )

        print(
            f"FACE {face_id}"
        )
        print(
            "-" * 60
        )

        print(
            f"Normal dot min  : {min_dot:.6f}"
        )

        print(
            f"Normal dot mean : {mean_dot:.6f}"
        )

        print(
            f"Normal dot max  : {max_dot:.6f}"
        )

        print(
            f"Negative ratio  : "
            f"{result['negative_ratio']:.3f}"
        )

        print(
            f"Neutral ratio   : "
            f"{result['neutral_ratio']:.3f}"
        )

        print(
            f"Positive ratio  : "
            f"{result['positive_ratio']:.3f}"
        )

        print(
            f"Mean draft      : {mean_draft}"
        )

        print(
            f"Min draft       : {min_draft}"
        )

        print(
            f"Max draft       : {max_draft}"
        )

        print(
            f"Draft status    : "
            f"{result['draft_status']}"
        )

        print()


if __name__ == "__main__":
    main()