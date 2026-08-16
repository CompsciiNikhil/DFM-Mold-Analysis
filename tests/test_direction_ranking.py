from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone

from analysis.direction_evaluator import collect_face_normals
from analysis.direction_ranking import rank_directions
from parting_line.directions import fibonacci_directions


STEP_FILE = "data/Part3.stp"


def main():
    reader = STEPControl_Reader()

    if reader.ReadFile(STEP_FILE) != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()
    shape = reader.OneShape()

    print("Collecting normals...")
    normals = collect_face_normals(shape, 3, 3)

    directions = fibonacci_directions(500)

    ranked = rank_directions(
        normals,
        directions,
        top_k=10,
    )

    print("\nTOP 10 MOLD DIRECTIONS")
    print("----------------------")

    for i, result in enumerate(ranked, start=1):

        d = result["direction"]

        print(
            f"{i:2d}. "
            f"Direction=({d[0]: .4f}, {d[1]: .4f}, {d[2]: .4f}) | "
            f"Score={result['score']:.6f} | "
            f"Undercut={result['undercut_ratio']:.4f}"
        )


if __name__ == "__main__":
    main()