from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
from OCC.Core.GeomAbs import GeomAbs_SurfaceType

reader = STEPControl_Reader()

if reader.ReadFile("data/Part3.stp") != IFSelect_RetDone:
    raise RuntimeError("STEP file could not be read.")

reader.TransferRoots()
shape = reader.OneShape()

target_ids = {37, 321, 322}

explorer = TopExp_Explorer(
    shape,
    TopAbs_FACE,
)

face_id = 0

print()
print("Z-FACING UNDERCUT GEOMETRY")
print("==========================")

while explorer.More():

    face = explorer.Current()
    face_id += 1

    if face_id in target_ids:

        adaptor = BRepAdaptor_Surface(
            face,
            True,
        )

        print()
        print(f"FACE {face_id}")
        print("--------")
        print(
            "Surface type :",
            adaptor.GetType()
        )
        print(
            "U range      :",
            adaptor.FirstUParameter(),
            "->",
            adaptor.LastUParameter(),
        )
        print(
            "V range      :",
            adaptor.FirstVParameter(),
            "->",
            adaptor.LastVParameter(),
        )

    explorer.Next()

