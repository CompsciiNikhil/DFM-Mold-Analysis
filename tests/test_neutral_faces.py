from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer

from geometry.normal_sampler import sample_face_normals
from analysis.dfm_face_analysis import analyze_face
from analysis.mold_direction import get_mold_direction


STEP_FILE = PROJECT_ROOT / "data" / "Part3.stp"


reader = STEPControl_Reader()

if reader.ReadFile(str(STEP_FILE)) != IFSelect_RetDone:
    raise RuntimeError("STEP file could not be read.")

reader.TransferRoots()
shape = reader.OneShape()

direction = get_mold_direction(shape)

explorer = TopExp_Explorer(
    shape,
    TopAbs_FACE,
)

face_id = 0

print()
print("NEUTRAL FACE DETAILS")
print("====================")
print(
    "ID | mean_draft | positive | neutral | negative"
)
print("----------------------------------------------")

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

    if result["neutral_ratio"] > 0.5:

        print(
            f"{face_id:3d} | "
            f"{result['draft']['mean_draft']:10.3f} | "
            f"{result['positive_ratio']:8.3f} | "
            f"{result['neutral_ratio']:7.3f} | "
            f"{result['negative_ratio']:8.3f}"
        )

    explorer.Next()
