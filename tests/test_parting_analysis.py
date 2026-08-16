import numpy as np

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer

from geometry.topology import (
    build_face_edge_adjacency,
    build_topology_maps,
)

from geometry.normal_sampler import sample_face_normals

from analysis.mold_direction import get_mold_direction

from analysis.parting_edges import (
    classify_face_normals,
    find_candidate_parting_edges,
    DEFAULT_NORMAL_TOLERANCE,
)

from analysis.edge_chains import (
    build_edge_vertex_map,
    group_edges_by_vertices,
)


STEP_FILE = "data/Part3.stp"


def main():

    # =========================================================
    # LOAD STEP
    # =========================================================

    reader = STEPControl_Reader()

    if reader.ReadFile(STEP_FILE) != IFSelect_RetDone:
        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    shape = reader.OneShape()

    # =========================================================
    # MOLD DIRECTION
    # =========================================================

    direction = get_mold_direction()

    print("\nPARTING ANALYSIS")
    print("----------------")

    print(
        f"Mold direction : "
        f"[{direction[0]:.6f}, "
        f"{direction[1]:.6f}, "
        f"{direction[2]:.6f}]"
    )

    print(
        f"Normal tolerance : "
        f"{DEFAULT_NORMAL_TOLERANCE:.6f}"
    )

    # =========================================================
    # CANONICAL TOPOLOGY
    # =========================================================

    (
        face_map,
        edge_map,
        vertex_map,
    ) = build_topology_maps(shape)

    face_edges, edge_faces = (
        build_face_edge_adjacency(shape)
    )

    print(
        f"Faces           : {face_map.Size()}"
    )

    print(
        f"Edges           : {edge_map.Size()}"
    )

    print(
        f"Vertices        : {vertex_map.Size()}"
    )

    # =========================================================
    # FACE CLASSIFICATION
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

        normals = sample_face_normals(
            face,
            3,
            3,
        )

        classification = (
            classify_face_normals(
                normals,
                direction,
            )
        )

        face_classifications[
            face_id
        ] = classification

        explorer.Next()

    # =========================================================
    # CLASSIFICATION SUMMARY
    # =========================================================

    positive_faces = sum(
        value == 1
        for value in face_classifications.values()
    )

    neutral_faces = sum(
        value == 0
        for value in face_classifications.values()
    )

    negative_faces = sum(
        value == -1
        for value in face_classifications.values()
    )

    print("\nFACE CLASSIFICATION")
    print("-------------------")

    print(
        f"Positive (+1) : "
        f"{positive_faces}"
    )

    print(
        f"Neutral  (0)  : "
        f"{neutral_faces}"
    )

    print(
        f"Negative (-1) : "
        f"{negative_faces}"
    )

    # =========================================================
    # CANDIDATE PARTING EDGES
    # =========================================================

    candidate_edges = (
        find_candidate_parting_edges(
            face_edges,
            edge_faces,
            face_classifications,
        )
    )

    print("\nPARTING EDGES")
    print("-------------")

    print(
        f"Candidate edges : "
        f"{len(candidate_edges)}"
    )

    # =========================================================
    # EDGE/VERTEX CONNECTIVITY
    # =========================================================

    (
        _,
        _,
        edge_vertices,
    ) = build_edge_vertex_map(
        shape,
        edge_map=edge_map,
        vertex_map=vertex_map,
    )

    chains = group_edges_by_vertices(
        candidate_edges,
        edge_vertices,
    )

    # =========================================================
    # CHAIN SUMMARY
    # =========================================================

    print("\nPARTING CHAINS")
    print("--------------")

    print(
        f"Connected chains : "
        f"{len(chains)}"
    )

    if chains:

        print("\nLargest chains:")

        for index, chain in enumerate(
            chains[:10],
            start=1,
        ):

            print(
                f"{index:2d}. "
                f"{len(chain)} edges"
            )

    # =========================================================
    # CANDIDATE EDGE IDS
    # =========================================================

    print("\nCANDIDATE EDGE IDS")
    print("------------------")

    print(
        candidate_edges
    )


if __name__ == "__main__":
    main()