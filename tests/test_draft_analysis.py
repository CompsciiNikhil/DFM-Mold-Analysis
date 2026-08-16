from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer

from geometry.normal_sampler import sample_face_normals
from analysis.draft_analysis import (
    analyze_face_draft,
    classify_draft,
)


STEP_FILE = PROJECT_ROOT / "data" / "Part3.stp"

MOLD_DIRECTION = [0.0, 0.0, 1.0]

MINIMUM_DRAFT = 3.0


def main():

    reader = STEPControl_Reader()

    if reader.ReadFile(str(STEP_FILE)) != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()

    shape = reader.OneShape()

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    face_id = 0

    results = []

    while explorer.More():

        face = explorer.Current()

        face_id += 1

        normals = sample_face_normals(
            face,
            3,
            3,
        )

        analysis = analyze_face_draft(
            normals,
            MOLD_DIRECTION,
        )

        if analysis["sample_count"] > 0:

            status = classify_draft(
                analysis["mean_draft"],
                MINIMUM_DRAFT,
            )

            results.append(
                (
                    face_id,
                    analysis,
                    status,
                )
            )

        explorer.Next()

    print()
    print("DFM DRAFT ANALYSIS")
    print("------------------")

    print(f"STEP file       : {STEP_FILE}")
    print(f"Mold direction  : {MOLD_DIRECTION}")
    print(f"Minimum draft   : {MINIMUM_DRAFT:.1f} degrees")
    print(f"Faces analyzed  : {len(results)}")

    print()
    print("FACE DRAFT RESULTS")
    print("-------------------")

    for face_id, analysis, status in results:

        print(
            f"Face {face_id:3d} | "
            f"Min={analysis['min_draft']:7.3f}° | "
            f"Mean={analysis['mean_draft']:7.3f}° | "
            f"Max={analysis['max_draft']:7.3f}° | "
            f"{status}"
        )

    low_faces = [
        face_id
        for face_id, analysis, status in results
        if status == "LOW"
    ]

    print()
    print("SUMMARY")
    print("-------")

    print(f"Faces with draft >= 3° : {len(results) - len(low_faces)}")
    print(f"Faces with draft <  3° : {len(low_faces)}")

    print()
    print("LOW-DRAFT FACE IDs")
    print("------------------")

    print(low_faces)


if __name__ == "__main__":
    main()