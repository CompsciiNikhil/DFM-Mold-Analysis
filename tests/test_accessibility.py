from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer

from geometry.normal_sampler import sample_face_normals
from analysis.accessibility import face_accessibility


STEP_FILE = "data/Part3.stp"


def main():
    reader = STEPControl_Reader()

    if reader.ReadFile(STEP_FILE) != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()
    shape = reader.OneShape()

    direction = [-0.0828395, -0.23046092, 0.96954906]

    explorer = TopExp_Explorer(shape, TopAbs_FACE)

    face_count = 0
    accessibility_values = []

    while explorer.More():

        face = explorer.Current()
        face_count += 1

        normals = sample_face_normals(face, 3, 3)

        accessibility = face_accessibility(
            normals,
            direction,
        )

        accessibility_values.append(accessibility)

        explorer.Next()

    average = sum(accessibility_values) / len(accessibility_values)

    print("\nACCESSIBILITY TEST")
    print("------------------")
    print(f"Faces processed       : {face_count}")
    print(f"Average accessibility: {average:.6f}")
    print(f"Fully accessible      : {sum(a == 1.0 for a in accessibility_values)}")
    print(f"Partially accessible : {sum(0.0 < a < 1.0 for a in accessibility_values)}")
    print(f"Inaccessible          : {sum(a == 0.0 for a in accessibility_values)}")


if __name__ == "__main__":
    main()