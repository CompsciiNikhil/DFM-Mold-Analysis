from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.BRep import BRep_Tool

from geometry.topology import build_topology_maps


STEP_FILE = "data/Part3.stp"

CANDIDATE_EDGES = [
    833,
    834,
    920,
    921,
]


def vertex_coordinates(vertex_map, vertex_id):

    vertex = vertex_map.FindKey(vertex_id)

    point = BRep_Tool.Pnt(vertex)

    return (
        point.X(),
        point.Y(),
        point.Z(),
    )


def main():

    reader = STEPControl_Reader()

    if reader.ReadFile(STEP_FILE) != IFSelect_RetDone:
        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    shape = reader.OneShape()

    (
        face_map,
        edge_map,
        vertex_map,
    ) = build_topology_maps(shape)

    print("\nFINAL CANDIDATE EDGES")
    print("---------------------")

    print(
        f"Candidates: {CANDIDATE_EDGES}"
    )

    for edge_id in CANDIDATE_EDGES:

        edge = edge_map.FindKey(edge_id)

        # Find vertices belonging to this edge.
        from OCC.Core.TopAbs import TopAbs_VERTEX
        from OCC.Core.TopExp import TopExp_Explorer

        explorer = TopExp_Explorer(
            edge,
            TopAbs_VERTEX,
        )

        vertex_ids = []

        while explorer.More():

            vertex = explorer.Current()

            vertex_id = vertex_map.FindIndex(
                vertex
            )

            if vertex_id > 0:
                vertex_ids.append(vertex_id)

            explorer.Next()

        vertex_ids = list(
            dict.fromkeys(vertex_ids)
        )

        print(
            f"\nEDGE {edge_id}"
        )

        print(
            f"Vertex IDs: {vertex_ids}"
        )

        for vertex_id in vertex_ids:

            x, y, z = vertex_coordinates(
                vertex_map,
                vertex_id,
            )

            print(
                f"  V{vertex_id}: "
                f"({x:.6f}, "
                f"{y:.6f}, "
                f"{z:.6f})"
            )


if __name__ == "__main__":
    main()