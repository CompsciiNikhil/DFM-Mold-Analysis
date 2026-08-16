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

from analysis.chain_points import order_chain_edges
from geometry.parting_wire import build_parting_wire


STEP_FILE = "data/Part3.stp"


def main():
    reader = STEPControl_Reader()

    if reader.ReadFile(STEP_FILE) != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()
    shape = reader.OneShape()

    direction = [-0.1664, -0.0942, 0.9816]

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

    ordered_edges = order_chain_edges(
        edge_objects,
        vertex_map,
    )

    wire = build_parting_wire(ordered_edges)

    print("\nPARTING WIRE TEST")
    print("-----------------")
    print(f"Candidate edges : {len(candidate_edges)}")
    print(f"Chain edges     : {len(largest_chain)}")
    print(f"Ordered edges   : {len(ordered_edges)}")
    print(f"Wire null       : {wire.IsNull()}")
    print(f"Wire closed     : {wire.Closed()}")

    if wire.Closed():
        print("Status          : VALID CLOSED B-REP WIRE")
    else:
        print("Status          : OPEN/INVALID WIRE")


if __name__ == "__main__":
    main()