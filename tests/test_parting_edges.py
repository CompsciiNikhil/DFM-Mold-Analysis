from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone

from geometry.topology import build_face_edge_adjacency
from geometry.normal_sampler import sample_face_normals
from analysis.mold_direction import get_mold_direction

from analysis.parting_edges import (
    classify_face_normals,
    find_candidate_parting_edges,
)

from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer


STEP_FILE = "data/Part3.stp"


def main():

    reader = STEPControl_Reader()

    if reader.ReadFile(STEP_FILE) != IFSelect_RetDone:
        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()
    shape = reader.OneShape()

    # Use the official selected mold direction.
    direction = get_mold_direction()

    face_edges, edge_faces = (
        build_face_edge_adjacency(shape)
    )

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

    candidate_edges = (
        find_candidate_parting_edges(
            face_edges,
            edge_faces,
            face_classifications,
        )
    )

    print("\nPARTING EDGE TEST")
    print("-----------------")
    print(
        f"Mold direction       : {direction}"
    )
    print(
        f"Faces classified     : "
        f"{len(face_classifications)}"
    )
    print(
        f"Edges in topology    : "
        f"{len(edge_faces)}"
    )
    print(
        f"Candidate parting edges: "
        f"{len(candidate_edges)}"
    )


if __name__ == "__main__":
    main()