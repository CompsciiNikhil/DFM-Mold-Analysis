from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer

from geometry.topology import build_face_edge_adjacency
from geometry.normal_sampler import sample_face_normals

from analysis.parting_edges import (
    classify_face_normals,
    find_candidate_parting_edges,
)

from analysis.edge_chains import (
    build_edge_vertex_map,
    group_edges_by_vertices,
)

from analysis.chain_points import get_ordered_chain_points


STEP_FILE = "data/Part3.stp"


def main():
    reader = STEPControl_Reader()

    if reader.ReadFile(STEP_FILE) != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()
    shape = reader.OneShape()

    from analysis.mold_direction import get_mold_direction
    direction = get_mold_direction()

    face_edges, edge_faces = build_face_edge_adjacency(shape)

    explorer = TopExp_Explorer(shape, TopAbs_FACE)

    face_classifications = {}
    face_id = 0

    while explorer.More():

        face = explorer.Current()
        face_id += 1

        normals = sample_face_normals(face, 3, 3)

        face_classifications[face_id] = classify_face_normals(
            normals,
            direction,
        )

        explorer.Next()

    candidate_edges = find_candidate_parting_edges(
        face_edges,
        edge_faces,
        face_classifications,
    )

    edge_map, vertex_map, edge_vertices = build_edge_vertex_map(shape)

    chains = group_edges_by_vertices(
        candidate_edges,
        edge_vertices,
    )

    largest_chain = chains[0]

    edge_objects = [
        edge_map.FindKey(edge_id)
        for edge_id in largest_chain
    ]

    points = get_ordered_chain_points(
        edge_objects,
        vertex_map,
    )

    print("\nCHAIN CLOSURE TEST")
    print("------------------")
    print(f"Edges        : {len(largest_chain)}")
    print(f"Points       : {len(points)}")

    if len(points) >= 2:

        first = points[0]
        last = points[-1]

        print(
            f"First point  : "
            f"({first[0]:.6f}, {first[1]:.6f}, {first[2]:.6f})"
        )

        print(
            f"Last point   : "
            f"({last[0]:.6f}, {last[1]:.6f}, {last[2]:.6f})"
        )

        if first == last:
            print("Status       : CLOSED")
        else:
            print("Status       : OPEN")


if __name__ == "__main__":
    main()