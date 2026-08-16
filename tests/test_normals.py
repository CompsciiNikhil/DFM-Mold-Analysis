from pathlib import Path

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer

from geometry.normal_sampler import sample_face_normals


STEP_FILE = Path(__file__).resolve().parent.parent / "data" / "Part3.stp"


def main():
    reader = STEPControl_Reader()

    if reader.ReadFile(str(STEP_FILE)) != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()
    shape = reader.OneShape()

    explorer = TopExp_Explorer(shape, TopAbs_FACE)

    face_count = 0
    total_samples = 0
    faces_without_normals = 0

    while explorer.More():

        face = explorer.Current()
        face_count += 1

        normals = sample_face_normals(face, 3, 3)

        total_samples += len(normals)

        if not normals:
            faces_without_normals += 1

        explorer.Next()

    print("\nNORMAL SAMPLING TEST")
    print("--------------------")
    print(f"Faces processed      : {face_count}")
    print(f"Normal samples       : {total_samples}")
    print(f"Faces without normals: {faces_without_normals}")


if __name__ == "__main__":
    main()