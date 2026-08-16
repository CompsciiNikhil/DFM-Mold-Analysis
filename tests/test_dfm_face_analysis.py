from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer

from analysis.dfm_face_analysis import (
    analyze_face,
    classify_face_result,
)


STEP_FILE = PROJECT_ROOT / "data" / "Part3.stp"

MOLD_DIRECTION = [0.0, 0.0, 1.0]

MINIMUM_DRAFT = 3.0


def main():

    reader = STEPControl_Reader()

    if reader.ReadFile(str(STEP_FILE)) != IFSelect_RetDone:
        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    shape = reader.OneShape()

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    face_id = 0

    counts = {
        "OK": 0,
        "LOW_DRAFT": 0,
        "UNDERCUT": 0,
        "OPPOSITE_FACING": 0,
        "NEUTRAL": 0,
        "UNANALYZED": 0,
    }

    results = []

    while explorer.More():

        face = explorer.Current()

        face_id += 1

        result = analyze_face(
            face,
            MOLD_DIRECTION,
            minimum_draft=MINIMUM_DRAFT,
        )

        classification = classify_face_result(
            result
        )

        counts[classification] += 1

        results.append(
            (
                face_id,
                result,
                classification,
            )
        )

        explorer.Next()

    print()
    print("DFM FACE ANALYSIS")
    print("=================")

    print(
        f"STEP file      : {STEP_FILE}"
    )

    print(
        f"Mold direction : {MOLD_DIRECTION}"
    )

    print(
        f"Minimum draft  : {MINIMUM_DRAFT:.1f} degrees"
    )

    print()

    print("CLASSIFICATION SUMMARY")
    print("----------------------")

    print(
        f"OK         : {counts['OK']}"
    )

    print(
        f"LOW_DRAFT  : {counts['LOW_DRAFT']}"
    )

    print(
        f"UNDERCUT        : {counts['UNDERCUT']}"
    )

    print(
        f"OPPOSITE_FACING : {counts['OPPOSITE_FACING']}"
    )

    print(
        f"NEUTRAL         : {counts['NEUTRAL']}"
    )

    print(
        f"UNANALYZED : {counts['UNANALYZED']}"
    )

    print()

    print("NON-OK FACES")
    print("-------------")

    for face_id, result, classification in results:

        if classification == "OK":
            continue

        draft = result["draft"]

        mean_draft = draft["mean_draft"]

        if mean_draft is None:
            mean_draft_text = "N/A"
        else:
            mean_draft_text = (
                f"{mean_draft:.3f}°"
            )

        print(
            f"Face {face_id:3d} | "
            f"Draft={mean_draft_text:>8} | "
            f"Access={result['accessibility']:.3f} | "
            f"+={result['positive_ratio']:.3f} | "
            f"0={result['neutral_ratio']:.3f} | "
            f"-={result['negative_ratio']:.3f} | "
            f"{classification}"
        )


if __name__ == "__main__":
    main()