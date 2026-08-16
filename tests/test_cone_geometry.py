from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRepAdaptor import BRepAdaptor_Surface


reader = STEPControl_Reader()

if reader.ReadFile("data/Part3.stp") != IFSelect_RetDone:
    raise RuntimeError("STEP file could not be read.")

reader.TransferRoots()
shape = reader.OneShape()

target_ids = {321, 322}

explorer = TopExp_Explorer(
    shape,
    TopAbs_FACE,
)

face_id = 0

print()
print("CONE GEOMETRY CHECK")
print("===================")

while explorer.More():

    face = explorer.Current()
    face_id += 1

    if face_id not in target_ids:
        explorer.Next()
        continue

    adaptor = BRepAdaptor_Surface(
        face,
        True,
    )

    print()
    print(f"FACE {face_id}")
    print("--------")

    cone = adaptor.Cone()

    apex = cone.Apex()
    axis = cone.Axis()
    direction = axis.Direction()

    print(
        "Apex :",
        f"({apex.X():.6f}, "
        f"{apex.Y():.6f}, "
        f"{apex.Z():.6f})"
    )

    print(
        "Axis direction :",
        f"({direction.X():.6f}, "
        f"{direction.Y():.6f}, "
        f"{direction.Z():.6f})"
    )

    print(
        "Semi-angle :",
        f"{cone.SemiAngle():.6f} rad"
    )

    print(
        "Semi-angle :",
        f"{cone.SemiAngle() * 180.0 / 3.141592653589793:.3f} deg"
    )

    explorer.Next()

