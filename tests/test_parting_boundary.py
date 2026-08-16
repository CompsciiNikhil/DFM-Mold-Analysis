import sys
from pathlib import Path

import numpy as np

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer


PROJECT_ROOT = (
    Path(__file__).resolve().parent.parent
)

sys.path.insert(
    0,
    str(PROJECT_ROOT),
)


from geometry.normal_sampler import (
    sample_face_normals,
)

from analysis.parting_boundary import (
    classify_normal,
    build_dynamic_parting_boundary,
    summarize_parting_boundary,
)


STEP_FILE = (
    PROJECT_ROOT
    / "data"
    / "Part3.stp"
)


MOLD_DIRECTION = np.array(
    [0.0, 0.0, 1.0],
    dtype=float,
)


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
# FACE CLASSIFICATION TEST
# =========================================================

def test_face_classification(shape):

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    counts = {
        1: 0,
        0: 0,
        -1: 0,
    }

    face_count = 0

    while explorer.More():

        face = explorer.Current()

        face_count += 1

        normals = sample_face_normals(
            face,
            3,
            3,
        )

        # Count the face according to the
        # dominant sampled-normal classification.
        classifications = []

        for _, _, normal in normals:

            classification = (
                classify_normal(
                    normal,
                    MOLD_DIRECTION,
                )
            )

            classifications.append(
                classification
            )

        if classifications:

            values, counts_unique = np.unique(
                classifications,
                return_counts=True,
            )

            dominant = int(
                values[
                    np.argmax(
                        counts_unique
                    )
                ]
            )

            counts[dominant] += 1

        explorer.Next()

    print()
    print(
        "FACE CLASSIFICATION"
    )
    print(
        "-------------------"
    )

    print(
        f"Faces          : {face_count}"
    )

    print(
        f"Accessible +1  : {counts[1]}"
    )

    print(
        f"Neutral 0      : {counts[0]}"
    )

    print(
        f"Opposite -1    : {counts[-1]}"
    )


# =========================================================
# PRODUCTION PARTING BOUNDARY TEST
# =========================================================

def test_dynamic_parting_boundary(shape):

    print()
    print(
        "DYNAMIC PARTING BOUNDARY"
    )
    print(
        "------------------------"
    )

    result = (
        build_dynamic_parting_boundary(
            shape,
            MOLD_DIRECTION,
        )
    )

    summary = (
        summarize_parting_boundary(
            result
        )
    )

    print(
        f"Success        : "
        f"{summary['success']}"
    )

    if not summary["success"]:

        print(
            f"Reason         : "
            f"{summary['reason']}"
        )

        return False

    print(
        f"Face A         : "
        f"{summary['face_a_id']}"
    )

    print(
        f"Face B         : "
        f"{summary['face_b_id']}"
    )

    print(
        f"Candidate edges: "
        f"{summary['candidate_edge_count']}"
    )

    print(
        f"Ordered edges  : "
        f"{summary['ordered_edge_count']}"
    )

    print(
        f"Closed         : "
        f"{summary['closed']}"
    )

    print(
        f"Symmetry error  : "
        f"{summary['symmetry_error']:.6f}"
    )

    bridge = result["bridge"]

    print()
    print(
        "SELECTED BRIDGE"
    )
    print(
        "---------------"
    )

    print(
        f"Pairing        : "
        f"{bridge['pairing']}"
    )

    print(
        f"Connector 1    : "
        f"{bridge['len1']:.6f}"
    )

    print(
        f"Connector 2    : "
        f"{bridge['len2']:.6f}"
    )

    print(
        f"Total connector: "
        f"{bridge['total_length']:.6f}"
    )

    print()
    print(
        "FINAL RESULT"
    )
    print(
        "------------"
    )

    if (
        result["success"]
        and result["closed"]
    ):

        print(
            "STATUS : "
            "CLOSED DYNAMIC PARTING LOOP"
        )

        return True

    print(
        "STATUS : "
        "PARTING LOOP NOT CLOSED"
    )

    return False


# =========================================================
# MAIN
# =========================================================

def main():

    print()
    print(
        "PARTING BOUNDARY TEST"
    )
    print(
        "====================="
    )

    print()
    print(
        f"STEP file : {STEP_FILE}"
    )

    shape = load_shape()

    test_face_classification(
        shape
    )

    success = (
        test_dynamic_parting_boundary(
            shape
        )
    )

    if not success:

        raise RuntimeError(
            "Dynamic parting boundary test failed."
        )


if __name__ == "__main__":
    main()