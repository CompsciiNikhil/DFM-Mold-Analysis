import os
import sys
from collections import defaultdict

# ---------------------------------------------------------
# Project root
# ---------------------------------------------------------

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

from geometry.topology import (
    build_face_edge_adjacency,
)

from geometry.normal_sampler import (
    sample_face_normals,
)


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
        return 0

    if positive / total > 0.5:
        return 1

    if negative / total > 0.5:
        return -1

    return 0


def main():

    # =========================================================
    # LOAD STEP
    # =========================================================

    reader = STEPControl_Reader()

    if reader.ReadFile(
        STEP_FILE
    ) != IFSelect_RetDone:

        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    shape = reader.OneShape()

    # =========================================================
    # TOPOLOGY
    # =========================================================

    face_edges, edge_faces = (
        build_face_edge_adjacency(
            shape
        )
    )

    # =========================================================
    # CLASSIFY FACES
    # =========================================================

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    face_classifications = {}

    face_id = 0

    while explorer.More():

        face = explorer.Current()

        face_id += 1

        face_classifications[
            face_id
        ] = classify_face(
            face
        )

        explorer.Next()

    # =========================================================
    # FIND NEUTRAL BRIDGE FACES
    # =========================================================

    bridge_faces = []

    for face_id, classification in (
        face_classifications.items()
    ):

        if classification != 0:
            continue

        neighboring_faces = set()

        for edge_id in face_edges.get(
            face_id,
            []
        ):

            for neighbor in edge_faces.get(
                edge_id,
                []
            ):

                if neighbor != face_id:

                    neighboring_faces.add(
                        neighbor
                    )

        has_positive = any(
            face_classifications.get(
                neighbor,
                0
            ) == 1
            for neighbor in neighboring_faces
        )

        has_negative = any(
            face_classifications.get(
                neighbor,
                0
            ) == -1
            for neighbor in neighboring_faces
        )

        if has_positive and has_negative:

            bridge_faces.append(
                face_id
            )

    # =========================================================
    # FIND TRANSITION EDGES
    # =========================================================

    transition_edges = set()

    edge_details = {}

    for face_id in bridge_faces:

        for edge_id in face_edges.get(
            face_id,
            []
        ):

            neighboring_faces = (
                edge_faces.get(
                    edge_id,
                    []
                )
            )

            has_positive = False
            has_negative = False
            has_neutral = False

            for neighbor in (
                neighboring_faces
            ):

                if neighbor == face_id:
                    continue

                classification = (
                    face_classifications.get(
                        neighbor,
                        0
                    )
                )

                if classification == 1:
                    has_positive = True

                elif classification == -1:
                    has_negative = True

                elif classification == 0:
                    has_neutral = True

            # -------------------------------------------------
            # A transition edge is a boundary edge of a bridge
            # face that touches one mold side.
            #
            # We record it if it separates the bridge region
            # from either the positive or negative side.
            # -------------------------------------------------

            if has_positive or has_negative:

                transition_edges.add(
                    edge_id
                )

                edge_details[
                    edge_id
                ] = {
                    "bridge_face":
                        face_id,

                    "faces":
                        neighboring_faces,

                    "positive":
                        has_positive,

                    "negative":
                        has_negative,

                    "neutral":
                        has_neutral,
                }

    # =========================================================
    # OUTPUT
    # =========================================================

    print(
        "\nBRIDGE TRANSITION EDGE ANALYSIS"
    )

    print(
        "--------------------------------"
    )

    print(
        f"Total faces       : "
        f"{len(face_classifications)}"
    )

    print(
        f"Neutral bridge faces : "
        f"{len(bridge_faces)}"
    )

    print(
        f"Transition edges  : "
        f"{len(transition_edges)}"
    )

    # ---------------------------------------------------------
    # All bridge faces
    # ---------------------------------------------------------

    print(
        "\nBRIDGE FACE IDS"
    )

    print(
        "---------------"
    )

    print(
        bridge_faces
    )

    # ---------------------------------------------------------
    # Transition edges
    # ---------------------------------------------------------

    print(
        "\nTRANSITION EDGE IDS"
    )

    print(
        "-------------------"
    )

    print(
        sorted(
            transition_edges
        )
    )

    # ---------------------------------------------------------
    # Detailed transition edges
    # ---------------------------------------------------------

    print(
        "\nTRANSITION EDGE DETAILS"
    )

    print(
        "-----------------------"
    )

    for edge_id in sorted(
        transition_edges
    ):

        data = edge_details[
            edge_id
        ]

        print(
            f"\nEDGE {edge_id}"
        )

        print(
            f"  Bridge face : "
            f"{data['bridge_face']}"
        )

        print(
            f"  Faces       : "
            f"{data['faces']}"
        )

        print(
            f"  + neighbor  : "
            f"{data['positive']}"
        )

        print(
            f"  - neighbor  : "
            f"{data['negative']}"
        )

        print(
            f"  neutral     : "
            f"{data['neutral']}"
        )

    # ---------------------------------------------------------
    # Specifically inspect the known Z=22 edges
    # ---------------------------------------------------------

    known_edges = [
        36,
        96,
        122,
        123,
        811,
        815,
        832,
        833,
        834,
        886,
        914,
        919,
        920,
        921,
    ]

    print(
        "\nKNOWN Z=22 EDGE CHECK"
    )

    print(
        "---------------------"
    )

    for edge_id in known_edges:

        if edge_id in transition_edges:

            status = (
                "TRANSITION"
            )

        else:

            status = (
                "NOT TRANSITION"
            )

        print(
            f"EDGE {edge_id:3d} : "
            f"{status}"
        )

    # ---------------------------------------------------------
    # Specifically Face 39
    # ---------------------------------------------------------

    print(
        "\nFACE 39 TRANSITION EDGES"
    )

    print(
        "------------------------"
    )

    face39_edges = []

    for edge_id in face_edges.get(
        39,
        []
    ):

        if edge_id in transition_edges:

            face39_edges.append(
                edge_id
            )

    print(
        face39_edges
    )


if __name__ == "__main__":
    main()