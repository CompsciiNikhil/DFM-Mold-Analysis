from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
from OCC.Core.TopAbs import TopAbs_REVERSED
import numpy as np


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
print("DIRECT SURFACE NORMAL CHECK")
print("===========================")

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

    u = (
        adaptor.FirstUParameter()
        + adaptor.LastUParameter()
    ) / 2.0

    v = (
        adaptor.FirstVParameter()
        + adaptor.LastVParameter()
    ) / 2.0

    point = adaptor.Value(u, v)

    p1 = adaptor.Value(u + 1e-5, v)
    p2 = adaptor.Value(u, v + 1e-5)

    du = np.array([
        p1.X() - point.X(),
        p1.Y() - point.Y(),
        p1.Z() - point.Z(),
    ])

    dv = np.array([
        p2.X() - point.X(),
        p2.Y() - point.Y(),
        p2.Z() - point.Z(),
    ])

    normal = np.cross(du, dv)

    length = np.linalg.norm(normal)

    if length > 1e-12:
        normal /= length

    if face.Orientation() == TopAbs_REVERSED:
        normal = -normal

    print()
    print(f"FACE {face_id}")
    print("--------")

    print(
        "Surface type :",
        adaptor.GetType()
    )

    print(
        "Sample point :",
        f"({point.X():.6f}, "
        f"{point.Y():.6f}, "
        f"{point.Z():.6f})"
    )

    print(
        "Direct normal:",
        f"({normal[0]:.6f}, "
        f"{normal[1]:.6f}, "
        f"{normal[2]:.6f})"
    )

    print(
        "Normal |Z|   :",
        f"{abs(normal[2]):.6f}"
    )

    explorer.Next()

