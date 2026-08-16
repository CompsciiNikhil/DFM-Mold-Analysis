from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer

from geometry.normal_sampler import sample_face_normals
from analysis.draft_analysis import analyze_face_draft


reader = STEPControl_Reader()

if reader.ReadFile("data/Part3.stp") != IFSelect_RetDone:
    raise RuntimeError("STEP file could not be read.")

reader.TransferRoots()
shape = reader.OneShape()

direction = [0.0, 0.0, 1.0]

explorer = TopExp_Explorer(
    shape,
    TopAbs_FACE,
)

values = []
face_id = 0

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
        direction,
    )

    if (
        analysis["mean_draft"] is not None
        and analysis["mean_draft"] < 3.0
    ):
        values.append(
            (
                face_id,
                analysis["min_draft"],
                analysis["mean_draft"],
                analysis["max_draft"],
            )
        )

    explorer.Next()


print()
print("LOW-DRAFT VERIFICATION")
print("=======================")

print(f"LOW-DRAFT COUNT : {len(values)}")

print(
    f"MIN OF MEANS    : "
    f"{min(x[2] for x in values):.9f}"
)

print(
    f"MAX OF MEANS    : "
    f"{max(x[2] for x in values):.9f}"
)

print()

print("UNIQUE MEANS")
print("------------")

print(
    sorted(
        set(
            round(x[2], 9)
            for x in values
        )
    )
)
