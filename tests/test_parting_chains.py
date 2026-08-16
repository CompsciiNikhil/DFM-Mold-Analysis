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
)

from analysis.edge_chains import (
    build_edge_vertex_map,
    group_edges_by_vertices,
)


STEP_FILE = "data/Part3.stp"


def main():

    reader = STEPControl_Reader()

    if reader.ReadFile(STEP_FILE) != IFSelect_RetDone:
        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    shape = reader.OneShape()

    direction = get_mold_direction()

    # ---------------------------------------------------------
    # Build canonical topology maps
    # ---------------------------------------------------------

    (
        face_map,
        edge_map,
        vertex_map,
    ) = build_topology_maps(shape)

    face_edges, edge_faces = (
        build_face_edge_adjacency(shape)
    )

    # ---------------------------------------------------------
    # Classify faces
    # ---------------------------------------------------------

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

        face_classifications[face_id] = (
            classify_face_normals(
                normals,
                direction,
            )
        )

        explorer.Next()

    # ---------------------------------------------------------
    # Find candidate parting edges
    # ---------------------------------------------------------

    candidate_edges = (
        find_candidate_parting_edges(
            face_edges,
            edge_faces,
            face_classifications,
        )
    )

    # ---------------------------------------------------------
    # Build edge/vertex connectivity using the
    # SAME canonical maps.
    # ---------------------------------------------------------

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

    print("\nPARTING CHAIN TEST")
    print("------------------")

    print(
        f"Mold direction  : {direction}"
    )

    print(
        f"Candidate edges : "
        f"{len(candidate_edges)}"
    )

    print(
        f"Connected chains: "
        f"{len(chains)}"
    )

    print("\nLargest chains:")

    for i, chain in enumerate(
        chains[:10],
        start=1,
    ):

        print(
            f"{i:2d}. "
            f"{len(chain)} edges"
        )


if __name__ == "__main__":
    main()