from pathlib import Path
import sys
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRep import BRep_Tool
from OCC.Core.BRepGProp import brepgprop_SurfaceProperties
from OCC.Core.GProp import GProp_GProps

from analysis.mold_direction import get_mold_direction
from analysis.dfm_face_analysis import analyze_face
from analysis.undercut_detection import evaluate_face_undercut


reader = STEPControl_Reader()

if reader.ReadFile("data/Part3.stp") != IFSelect_RetDone:
    raise RuntimeError("STEP file could not be read.")

reader.TransferRoots()
shape = reader.OneShape()

direction = get_mold_direction(shape)

explorer = TopExp_Explorer(
    shape,
    TopAbs_FACE,
)

face_id = 0
undercuts = []

while explorer.More():

    face = explorer.Current()
    face_id += 1

    result = analyze_face(
        face,
        direction,
        minimum_draft=3.0,
        samples_u=3,
        samples_v=3,
    )

    if result.get("opposite_facing", False):

        geometric = evaluate_face_undercut(
            face,
            shape,
            result,
            direction,
            samples_u=3,
            samples_v=3,
            ray_length=100.0,
        )

        if geometric.get("geometric_undercut", False):

            props = GProp_GProps()

            brepgprop_SurfaceProperties(
                face,
                props,
            )

            center = props.CentreOfMass()

            area = props.Mass()

            undercuts.append(
                (
                    face_id,
                    area,
                    center.X(),
                    center.Y(),
                    center.Z(),
                )
            )

    explorer.Next()


print()
print("UNDERCUT FACE CENTERS")
print("=====================")
print("ID | Area | X | Y | Z")
print("---------------------")

for face_id, area, x, y, z in undercuts:

    print(
        f"{face_id:3d} | "
        f"{area:8.3f} | "
        f"{x:8.3f} | "
        f"{y:8.3f} | "
        f"{z:8.3f}"
    )

print()
print(f"TOTAL UNDERCUT FACES : {len(undercuts)}")
