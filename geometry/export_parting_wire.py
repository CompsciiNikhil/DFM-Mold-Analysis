from pathlib import Path

from OCC.Core.STEPControl import STEPControl_Writer, STEPControl_AsIs
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.STEPControl import STEPControl_Reader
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


STEP_FILE = Path(__file__).resolve().parent.parent / "data" / "Part3.stp"
OUTPUT_FILE = (
    Path(__file__).resolve().parent.parent
    / "reports"
    / "Part3_parting_wire.step"
)


def main():

    reader = STEPControl_Reader()

    if reader.ReadFile(str(STEP_FILE)) != IFSelect_RetDone:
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

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    writer = STEPControl_Writer()

    writer.Transfer(
        wire,
        STEPControl_AsIs,
    )

    status = writer.Write(str(OUTPUT_FILE))

    if status != IFSelect_RetDone:
        raise RuntimeError("Failed to write STEP file.")

    print("\nPARTING WIRE EXPORT")
    print("-------------------")
    print(f"Edges       : {len(ordered_edges)}")
    print(f"Closed      : {wire.Closed()}")
    print(f"Output file : {OUTPUT_FILE}")


if __name__ == "__main__":
    main()