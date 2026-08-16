import os
import sys

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE

from geometry.topology import (
    build_face_edge_adjacency,
    build_topology_maps,
)

from geometry.normal_sampler import (
    sample_face_normals,
)


STEP_FILE = "data/Part3.stp"

TOLERANCE = 0.05


# ---------------------------------------------------------
# The dominant closed wire we already discovered
# ---------------------------------------------------------

DOMINANT_WIRE = [
    920,
    914,
    919,
    886,
    921,
    96,
    833,
    811,
    832,
    815,
    834,
]


def classify_face(face):

    normals = sample_face_normals(
        face,
        5,
        5,
    )

    positive = 0
    negative = 0
    neutral = 0

    for _, _, normal in normals:

        dot = float(normal.Z())

        if dot > TOLERANCE:
            positive += 1

        elif dot < -TOLERANCE:
            negative += 1

        else:
            neutral += 1

    total = len(normals)

    if total == 0:
        return 0

    if positive / total > 0.5:
        return 1

    if negative / total > 0.5:
        return -1

    return 0


def class_name(value):

    if value == 1:
        return "+1"

    if value == -1:
        return "-1"

    return "0"


def main():

    # =====================================================
    # LOAD STEP
    # =====================================================

    reader = STEPControl_Reader()

    if reader.ReadFile(
        STEP_FILE
    ) != IFSelect_RetDone:

        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    shape = reader.OneShape()

    # =====================================================
    # TOPOLOGY
    # =====================================================

    (
        face_map,
        edge_map,
        vertex_map,
    ) = build_topology_maps(shape)

    face_edges, edge_faces = (
        build_face_edge_adjacency(shape)
    )

    # =====================================================
    # CLASSIFY EVERY FACE
    # =====================================================

    face_classifications = {}

    for face_id in range(
        1,
        face_map.Size() + 1,
    ):

        face = face_map.FindKey(
            face_id
        )

        face_classifications[
            face_id
        ] = classify_face(
            face
        )

    # =====================================================
    # INSPECT DOMINANT WIRE
    # =====================================================

    print(
        "\nDOMINANT WIRE FACE PATTERN"
    )

    print(
        "---------------------------"
    )

    print(
        f"Wire edges : "
        f"{len(DOMINANT_WIRE)}"
    )

    print()

    for index, edge_id in enumerate(
        DOMINANT_WIRE,
        start=1,
    ):

        faces = edge_faces.get(
            edge_id,
            []
        )

        classes = [
            face_classifications.get(
                face_id,
                0
            )
            for face_id in faces
        ]

        print(
            f"{index:2d}. EDGE {edge_id}"
        )

        print(
            f"    Faces : {faces}"
        )

        print(
            "    Classes : "
            + " / ".join(
                class_name(c)
                for c in classes
            )
        )

        for face_id, classification in zip(
            faces,
            classes,
        ):

            print(
                f"      Face {face_id:3d}"
                f" -> {class_name(classification)}"
            )

        print()

    # =====================================================
    # SUMMARY
    # =====================================================

    print(
        "EDGE CLASSIFICATION SUMMARY"
    )

    print(
        "----------------------------"
    )

    counts = {}

    for edge_id in DOMINANT_WIRE:

        faces = edge_faces.get(
            edge_id,
            []
        )

        classes = tuple(
            sorted(
                face_classifications.get(
                    face_id,
                    0
                )
                for face_id in faces
            )
        )

        counts[classes] = (
            counts.get(classes, 0) + 1
        )

    for classes, count in sorted(
        counts.items()
    ):

        label = " / ".join(
            class_name(c)
            for c in classes
        )

        print(
            f"{label:15s} : "
            f"{count} edges"
        )

    # =====================================================
    # CHECK WHICH EDGES ARE DIRECT +/-
    # =====================================================

    print(
        "\nDIRECT + / - EDGES"
    )

    print(
        "-------------------"
    )

    direct = []

    for edge_id in DOMINANT_WIRE:

        faces = edge_faces.get(
            edge_id,
            []
        )

        classes = {
            face_classifications.get(
                face_id,
                0
            )
            for face_id in faces
        }

        if 1 in classes and -1 in classes:

            direct.append(
                edge_id
            )

    print(
        direct
    )

    # =====================================================
    # CHECK WHICH EDGES TOUCH NEUTRAL
    # =====================================================

    print(
        "\nEDGES TOUCHING NEUTRAL FACE"
    )

    print(
        "----------------------------"
    )

    neutral_touching = []

    for edge_id in DOMINANT_WIRE:

        faces = edge_faces.get(
            edge_id,
            []
        )

        classes = {
            face_classifications.get(
                face_id,
                0
            )
            for face_id in faces
        }

        if 0 in classes:

            neutral_touching.append(
                edge_id
            )

    print(
        neutral_touching
    )

    # =====================================================
    # CHECK WHICH EDGES HAVE NO NEUTRAL
    # =====================================================

    print(
        "\nEDGES WITHOUT NEUTRAL FACE"
    )

    print(
        "---------------------------"
    )

    for edge_id in DOMINANT_WIRE:

        faces = edge_faces.get(
            edge_id,
            []
        )

        classes = {
            face_classifications.get(
                face_id,
                0
            )
            for face_id in faces
        }

        if 0 not in classes:

            print(
                edge_id,
                [
                    class_name(c)
                    for c in classes
                ]
            )


if __name__ == "__main__":
    main()