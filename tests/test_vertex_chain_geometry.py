from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopTools import TopTools_IndexedMapOfShape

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

from analysis.chain_geometry import count_chain_endpoints

from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer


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

    edge_map, vertex_map, edge_vertices = build_edge_vertex_map(
        shape
    )

    chains = group_edges_by_vertices(
        candidate_edges,
        edge_vertices,
    )

    largest_chain = chains[0]

    edge_objects = [
        edge_map.FindKey(edge_id)
        for edge_id in largest_chain
    ]

    endpoints = count_chain_endpoints(edge_objects)

    print("\nVERTEX CHAIN GEOMETRY")
    print("---------------------")
    print(f"Candidate edges : {len(candidate_edges)}")
    print(f"Total chains    : {len(chains)}")
    print(f"Largest chain   : {len(largest_chain)} edges")
    print(f"Endpoints       : {endpoints}")

    if endpoints == 0:
        print("Status          : CLOSED")
    elif endpoints == 2:
        print("Status          : OPEN")
    else:
        print("Status          : COMPLEX")


if __name__ == "__main__":
    main()