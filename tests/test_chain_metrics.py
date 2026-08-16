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
from analysis.chain_metrics import calculate_chain_metrics


STEP_FILE = "data/Part3.stp"


def main():
    reader = STEPControl_Reader()

    if reader.ReadFile(STEP_FILE) != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()
    shape = reader.OneShape()

    direction = [-0.1664, -0.0942, 0.9816]

    # Build face/edge topology.
    face_edges, edge_faces = build_face_edge_adjacency(shape)

    # Classify faces.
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

    # Find candidate parting edges.
    candidate_edges = find_candidate_parting_edges(
        face_edges,
        edge_faces,
        face_classifications,
    )

    # Build actual edge-vertex connectivity.
    edge_map, vertex_map, edge_vertices = build_edge_vertex_map(
        shape
    )

    chains = group_edges_by_vertices(
        candidate_edges,
        edge_vertices,
    )

    # Select largest connected chain.
    largest_chain = chains[0]

    edge_objects = [
        edge_map.FindKey(edge_id)
        for edge_id in largest_chain
    ]

    # IMPORTANT:
    # Preserve the actual geometric order of the chain.
    points = get_ordered_chain_points(
        edge_objects,
        vertex_map,
    )

    metrics = calculate_chain_metrics(points)

    print("\nPARTING CHAIN METRICS")
    print("---------------------")
    print(f"Edges       : {len(largest_chain)}")
    print(f"Points      : {len(points)}")
    print(f"Length      : {metrics['length']:.4f}")
    print(
        f"Z range     : "
        f"{metrics['z_min']:.4f} to "
        f"{metrics['z_max']:.4f}"
    )
    print(
        f"X range     : "
        f"{metrics['x_min']:.4f} to "
        f"{metrics['x_max']:.4f}"
    )
    print(
        f"Y range     : "
        f"{metrics['y_min']:.4f} to "
        f"{metrics['y_max']:.4f}"
    )


if __name__ == "__main__":
    main()