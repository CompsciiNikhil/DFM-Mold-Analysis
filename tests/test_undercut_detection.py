from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer

from analysis.dfm_face_analysis import (
    analyze_face,
    merge_undercut_result,
)

from analysis.undercut_detection import (
    evaluate_face_undercut,
)


# =========================================================
# CONFIGURATION
# =========================================================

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

RAY_LENGTH = 100.0


# =========================================================
# MAIN
# =========================================================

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
    # HEADER
    # -----------------------------------------------------

    print()
    print(
        "GEOMETRIC UNDERCUT DETECTION V3"
    )
    print(
        "==============================="
    )

    print()
    print(
        f"STEP file       : {STEP_FILE}"
    )

    print(
        f"Faces           : {len(faces)}"
    )

    print(
        f"Mold direction  : "
        f"{MOLD_DIRECTION.tolist()}"
    )

    print(
        f"Ray length      : {RAY_LENGTH:.1f}"
    )

    # -----------------------------------------------------
    # FIRST PASS
    # IDENTIFY OPPOSITE-FACING CANDIDATES
    # -----------------------------------------------------

    candidates = []

    face_results = {}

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

        face_results[
            face_id
        ] = result

        if result.get(
            "opposite_facing",
            False,
        ):

            candidates.append(
                face_id
            )

    # -----------------------------------------------------
    # CANDIDATE SUMMARY
    # -----------------------------------------------------

    print()
    print(
        "OPPOSITE-FACING CANDIDATES"
    )
    print(
        "--------------------------"
    )

    print(
        f"Candidate faces : "
        f"{len(candidates)}"
    )

    print(
        candidates
    )

    # -----------------------------------------------------
    # GEOMETRIC TEST
    # -----------------------------------------------------

    print()
    print(
        "GEOMETRIC ACCESSIBILITY TEST"
    )
    print(
        "-----------------------------"
    )

    results = []

    for face_id in candidates:

        face = faces[
            face_id - 1
        ]

        base_result = face_results[
            face_id
        ]

               # -------------------------------------------------
        # GEOMETRIC UNDERCUT ANALYSIS
        # -------------------------------------------------

        undercut_result = evaluate_face_undercut(
            face,
            shape,
            base_result,
            MOLD_DIRECTION,
            samples_u=SAMPLES_U,
            samples_v=SAMPLES_V,
            ray_length=RAY_LENGTH,
        )

        # -------------------------------------------------
        # MERGE GEOMETRIC RESULT
        # -------------------------------------------------

        face_result = merge_undercut_result(
            base_result,
            undercut_result,
        )

        # -------------------------------------------------
        # STORE RESULTS
        # -------------------------------------------------

        results.append(
            (
                face_id,
                undercut_result,
                face_result,
            )
        )

        # -------------------------------------------------
        # UNDERCUT DATA
        # -------------------------------------------------

        undercut = undercut_result.get(
            "undercut",
            undercut_result,
        )

        print()
        print(
            f"FACE {face_id}"
        )

        print(
            "-" * 60
        )

        print(
            "Opposite-facing : YES"
        )

        print(
            f"Samples         : "
            f"{undercut['sample_count']}"
        )

        print(
            f"Blocked         : "
            f"{undercut['blocked_samples']}"
        )

        print(
            f"Accessible      : "
            f"{undercut['clear_samples']}"
        )

        print(
            f"Blocked ratio   : "
            f"{undercut['blocked_ratio']:.3f}"
        )

        print(
            f"Accessible ratio: "
            f"{undercut['accessible_ratio']:.3f}"
        )

        print(
            f"Confidence      : "
            f"{undercut.get('undercut_confidence', 'UNKNOWN')}"
        )
        
        # -------------------------------------------------
        # OBSTRUCTION DETAILS
        # -------------------------------------------------

        print()
        print(
            "OBSTRUCTION DETAILS"
        )
        print(
            "-------------------"
        )

        sample_results = undercut.get(
            "sample_results",
            [],
        )

        blocked_samples = [
            sample
            for sample in sample_results
            if sample["blocked"]
        ]

        if not blocked_samples:

            print(
                "No ray obstruction detected."
            )

        else:

            for sample in blocked_samples:

                distance = sample[
                    "first_distance"
                ]

                hit_face = sample[
                    "hit_face"
                ]

                # -----------------------------------------
                # DETERMINE MODEL FACE ID
                # -----------------------------------------

                hit_face_id = None

                if hit_face is not None:

                    for model_face_id, model_face in enumerate(
                        faces,
                        start=1,
                    ):

                        try:

                            if hit_face.IsSame(
                                model_face
                            ):

                                hit_face_id = (
                                    model_face_id
                                )

                                break

                        except Exception:
                            continue

                # -----------------------------------------
                # BLOCKER INFORMATION
                # -----------------------------------------

                blocker_dot = sample.get(
                    "blocker_dot",
                    None,
                )

                blocker_opposite = sample.get(
                    "blocker_opposite",
                    None,
                )

                if blocker_dot is not None:

                    print(
                        f"Sample {sample['index']:2d} | "
                        f"Distance : "
                        f"{distance:.6f} | "
                        f"Blocking face : "
                        f"{hit_face_id} | "
                        f"Blocker dot : "
                        f"{blocker_dot:.6f}"
                    )

                else:

                    print(
                        f"Sample {sample['index']:2d} | "
                        f"Distance : "
                        f"{distance:.6f} | "
                        f"Blocking face : "
                        f"{hit_face_id} | "
                        f"Blocker dot : N/A"
                    )

                if blocker_opposite is not None:

                    print(
                        f"             | "
                        f"Blocker opposite : "
                        f"{'YES' if blocker_opposite else 'NO'}"
                    )

        # -------------------------------------------------
        # FINAL FACE RESULT
        # -------------------------------------------------

        print()

        print(
            "Geometric undercut : "
            f"{'YES' if face_result['geometric_undercut'] else 'NO'}"
        )

        print(
            "Confidence         : "
            f"{face_result.get('undercut_confidence', 'UNKNOWN')}"
        )

    # =====================================================
    # SUMMARY
    # =====================================================

    geometric_undercuts = [
        face_id
        for face_id, undercut_result, face_result
        in results
        if face_result[
            "geometric_undercut"
        ]
    ]

    accessible_faces = [
        face_id
        for face_id, undercut_result, face_result
        in results
        if not face_result[
            "geometric_undercut"
        ]
    ]

    # -----------------------------------------------------
    # SUMMARY OUTPUT
    # -----------------------------------------------------

    print()
    print(
        "RESULT SUMMARY"
    )
    print(
        "--------------"
    )

    print(
        f"Opposite-facing candidates : "
        f"{len(candidates)}"
    )

    print(
        f"Geometric undercuts        : "
        f"{len(geometric_undercuts)}"
    )

    print(
        f"Not geometrically blocked  : "
        f"{len(accessible_faces)}"
    )

    print()

    print(
        "GEOMETRIC UNDERCUT FACES"
    )
    print(
        "------------------------"
    )

    print(
        geometric_undercuts
    )

    print()

    print(
        "NON-UNDERCUT OPPOSITE FACES"
    )
    print(
        "---------------------------"
    )

    print(
        accessible_faces
    )

    # -----------------------------------------------------
    # FINAL STATUS
    # -----------------------------------------------------

    print()
    print(
        "FINAL RESULT"
    )
    print(
        "------------"
    )

    if geometric_undercuts:

        print(
            "STATUS : GEOMETRIC UNDERCUTS DETECTED"
        )

    else:

        print(
            "STATUS : NO GEOMETRIC UNDERCUTS DETECTED"
        )


if __name__ == "__main__":
    main()