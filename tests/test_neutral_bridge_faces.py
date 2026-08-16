import os
import sys
from collections import defaultdict, deque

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
from OCC.Core.TopExp import TopExp_Explorer

from geometry.topology import build_face_edge_adjacency
from geometry.normal_sampler import sample_face_normals


STEP_FILE = "data/Part3.stp"

TOLERANCE = 0.05


def classify_face(face):

    samples = sample_face_normals(
        face,
        5,
        5,
    )

    positive = 0
    negative = 0
    neutral = 0

    for _, _, normal in samples:

        dot = normal.Z()

        if dot > TOLERANCE:
            positive += 1

        elif dot < -TOLERANCE:
            negative += 1

        else:
            neutral += 1

    total = len(samples)

    if total == 0:
        return 0, 0.0, 0.0

    positive_ratio = (
        positive / total
    )

    negative_ratio = (
        negative / total
    )

    if positive_ratio > 0.5:
        classification = 1

    elif negative_ratio > 0.5:
        classification = -1

    else:
        classification = 0

    return (
        classification,
        positive_ratio,
        negative_ratio,
    )


def main():

    reader = STEPControl_Reader()

    if reader.ReadFile(
        STEP_FILE
    ) != IFSelect_RetDone:

        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    shape = reader.OneShape()

    face_edges, edge_faces = (
        build_face_edge_adjacency(
            shape
        )
    )

    # ---------------------------------------------------------
    # Classify all faces
    # ---------------------------------------------------------

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    classifications = {}

    face_id = 0

    while explorer.More():

        face = explorer.Current()

        face_id += 1

        (
            classification,
            positive_ratio,
            negative_ratio,
        ) = classify_face(face)

        classifications[
            face_id
        ] = {
            "class": classification,
            "positive_ratio":
                positive_ratio,
            "negative_ratio":
                negative_ratio,
        }

        explorer.Next()

    # ---------------------------------------------------------
    # Find neutral faces touching both
    # positive and negative regions.
    # ---------------------------------------------------------

    bridge_faces = []

    for neutral_face, data in (
        classifications.items()
    ):

        if data["class"] != 0:
            continue

        neighboring_faces = set()

        for edge_id, faces in (
            edge_faces.items()
        ):

            if neutral_face not in faces:
                continue

            for face_id in faces:

                if face_id != neutral_face:
                    neighboring_faces.add(
                        face_id
                    )

        has_positive = any(
            classifications[
                f
            ]["class"] == 1
            for f in neighboring_faces
        )

        has_negative = any(
            classifications[
                f
            ]["class"] == -1
            for f in neighboring_faces
        )

        if has_positive and has_negative:

            bridge_faces.append(
                neutral_face
            )

    # ---------------------------------------------------------
    # Output
    # ---------------------------------------------------------

    print(
        "\nNEUTRAL BRIDGE FACE ANALYSIS"
    )

    print(
        "----------------------------"
    )

    print(
        f"Total faces : "
        f"{len(classifications)}"
    )

    print(
        f"Neutral bridge faces : "
        f"{len(bridge_faces)}"
    )

    print(
        "\nBRIDGE FACES"
    )

    print(
        "------------"
    )

    for face_id in bridge_faces:

        data = classifications[
            face_id
        ]

        boundary_edges = face_edges.get(
            face_id,
            []
        )

        print(
            f"\nFACE {face_id}"
        )

        print(
            f"  Positive ratio : "
            f"{data['positive_ratio']:.3f}"
        )

        print(
            f"  Negative ratio : "
            f"{data['negative_ratio']:.3f}"
        )

        print(
            f"  Boundary edges : "
            f"{len(boundary_edges)}"
        )

        print(
            f"  Edge IDs       : "
            f"{boundary_edges}"
        )

        # Show neighboring face classifications

        neighbors = set()

        for edge_id in boundary_edges:

            for neighbor in edge_faces.get(
                edge_id,
                []
            ):

                if neighbor != face_id:

                    neighbors.add(
                        neighbor
                    )

        print(
            "  Neighbor faces:"
        )

        for neighbor in sorted(
            neighbors
        ):

            neighbor_data = (
                classifications[
                    neighbor
                ]
            )

            print(
                f"    Face {neighbor}: "
                f"class="
                f"{neighbor_data['class']}"
            )

    # ---------------------------------------------------------
    # Specifically inspect Face 39
    # ---------------------------------------------------------

    print(
        "\nFACE 39 CHECK"
    )

    print(
        "-------------"
    )

    if 39 in classifications:

        data = classifications[39]

        print(
            f"Classification : "
            f"{data['class']}"
        )

        print(
            f"Positive ratio : "
            f"{data['positive_ratio']:.3f}"
        )

        print(
            f"Negative ratio : "
            f"{data['negative_ratio']:.3f}"
        )

        if 39 in bridge_faces:

            print(
                "Status         : "
                "NEUTRAL BRIDGE FACE"
            )

        else:

            print(
                "Status         : "
                "NOT A DIRECT BRIDGE FACE"
            )


if __name__ == "__main__":
    main()