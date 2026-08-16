import numpy as np

from OCC.Core.BRepGProp import brepgprop_SurfaceProperties
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
from OCC.Core.GeomAbs import GeomAbs_Plane


# =========================================================
# VECTOR UTILITIES
# =========================================================

def normalize(vector):

    vector = np.asarray(
        vector,
        dtype=float,
    )

    magnitude = np.linalg.norm(vector)

    if magnitude <= 1e-12:
        raise ValueError(
            "Vector cannot have zero length."
        )

    return vector / magnitude


# =========================================================
# FACE CENTROID
# =========================================================

def face_centroid(face):

    props = GProp_GProps()

    brepgprop_SurfaceProperties(
        face,
        props,
    )

    point = props.CentreOfMass()

    return np.array(
        [
            point.X(),
            point.Y(),
            point.Z(),
        ],
        dtype=float,
    )


# =========================================================
# FACE NORMAL
# =========================================================

def face_normal(face):

    from geometry.normal_sampler import (
        sample_face_normals,
    )

    normals = sample_face_normals(
        face,
        3,
        3,
    )

    if not normals:
        raise RuntimeError(
            "Could not sample face normal."
        )

    vectors = []

    for _, _, normal in normals:

        vector = np.array(
            [
                normal.X(),
                normal.Y(),
                normal.Z(),
            ],
            dtype=float,
        )

        magnitude = np.linalg.norm(
            vector
        )

        if magnitude > 1e-12:
            vectors.append(
                vector / magnitude
            )

    if not vectors:
        raise RuntimeError(
            "Could not obtain valid face normals."
        )

    # Average sampled normals.
    vector = np.mean(
        np.asarray(vectors),
        axis=0,
    )

    return normalize(
        vector
    )

# =========================================================
# SLIDER AXIS
# =========================================================

def dominant_slider_direction(
    normal,
    mold_direction,
):
    """
    Determine the dominant lateral direction
    required to release a face.

    The mold direction itself is excluded.

    Returns
    -------
    name, direction
    """

    normal = normalize(normal)
    mold_direction = normalize(
        mold_direction
    )

    axes = [
        ("X+", np.array([1.0, 0.0, 0.0])),
        ("X-", np.array([-1.0, 0.0, 0.0])),
        ("Y+", np.array([0.0, 1.0, 0.0])),
        ("Y-", np.array([0.0, -1.0, 0.0])),
    ]

    best_name = None
    best_direction = None
    best_score = -1.0

    for name, direction in axes:

        # Ignore directions parallel to mold opening.
        alignment = abs(
            np.dot(
                direction,
                mold_direction,
            )
        )

        if alignment > 0.9:
            continue

        score = abs(
            np.dot(
                normal,
                direction,
            )
        )

        if score > best_score:

            best_score = score
            best_name = name
            best_direction = direction

    return (
        best_name,
        best_direction,
    )


# =========================================================
# UNDERCUT FACE RECORD
# =========================================================

def build_undercut_record(
    face_id,
    face,
    mold_direction,
):

    normal = face_normal(
        face
    )

    centroid = face_centroid(
        face
    )

    slider_name, slider_direction = (
        dominant_slider_direction(
            normal,
            mold_direction,
        )
    )

    return {
        "face_id": int(face_id),

        "centroid": centroid,

        "normal": normal,

        "slider_name": slider_name,

        "slider_direction": slider_direction,

        "normal_alignment": float(
            abs(
                np.dot(
                    normal,
                    slider_direction,
                )
            )
        ),
    }


# =========================================================
# GROUP UNDERCUTS
# =========================================================

def group_undercut_faces(
    face_map,
    undercut_face_ids,
    mold_direction,
):

    groups = {
        "SLIDER_X+": [],
        "SLIDER_X-": [],
        "SLIDER_Y+": [],
        "SLIDER_Y-": [],
    }

    records = []

    for face_id in undercut_face_ids:

        face = face_map.FindKey(
            int(face_id)
        )

        if face.IsNull():
            continue

        record = build_undercut_record(
            face_id,
            face,
            mold_direction,
        )

        records.append(
            record
        )

        slider_name = record[
            "slider_name"
        ]

        if slider_name is not None:

            groups[
                f"SLIDER_{slider_name}"
            ].append(
                record
            )

    return {
        "groups": groups,
        "records": records,
    }


# =========================================================
# GROUP SUMMARY
# =========================================================

def summarize_groups(
    grouped,
):

    groups = grouped[
        "groups"
    ]

    summary = {}

    for name, records in groups.items():

        if not records:

            summary[name] = {
                "count": 0,
                "faces": [],
            }

            continue

        summary[name] = {
            "count": len(records),

            "faces": [
                record["face_id"]
                for record in records
            ],
        }

    return summary