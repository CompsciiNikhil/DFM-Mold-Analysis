from pathlib import Path
import sys
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRepGProp import brepgprop_SurfaceProperties
from OCC.Core.GProp import GProp_GProps

from geometry.normal_sampler import sample_face_normals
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
items = []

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

            normals = sample_face_normals(
                face,
                3,
                3,
            )

            normal_vectors = []

            for _, _, normal in normals:
                normal_vectors.append([
                    normal.X(),
                    normal.Y(),
                    normal.Z(),
                ])

            if normal_vectors:
                mean_normal = np.mean(
                    normal_vectors,
                    axis=0,
                )

                magnitude = np.linalg.norm(
                    mean_normal
                )

                if magnitude > 1e-12:
                    mean_normal /= magnitude

            else:
                mean_normal = np.zeros(3)

            items.append({
                "id": face_id,
                "x": center.X(),
                "y": center.Y(),
                "z": center.Z(),
                "normal": mean_normal,
            })

    explorer.Next()


print()
print("UNDERCUT REGIONS / SLIDER DIAGNOSTIC")
print("====================================")

for item in items:

    n = item["normal"]

    print(
        f"Face {item['id']:3d} | "
        f"Center=({item['x']:7.3f}, "
        f"{item['y']:7.3f}, "
        f"{item['z']:7.3f}) | "
        f"Normal=({n[0]:7.3f}, "
        f"{n[1]:7.3f}, "
        f"{n[2]:7.3f})"
    )

print()
print(f"TOTAL UNDERCUT FACES : {len(items)}")
