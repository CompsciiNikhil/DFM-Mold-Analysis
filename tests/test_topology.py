from pathlib import Path

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone

from geometry.topology import build_face_edge_adjacency


STEP_FILE = Path(__file__).resolve().parent.parent / "data" / "Part3.stp"


def main():
    reader = STEPControl_Reader()

    if reader.ReadFile(str(STEP_FILE)) != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()
    shape = reader.OneShape()

    face_edges, edge_faces = build_face_edge_adjacency(shape)

    shared_edges = 0
    boundary_edges = 0
    non_manifold_edges = 0

    for faces in edge_faces.values():

        if len(faces) == 2:
            shared_edges += 1

        elif len(faces) == 1:
            boundary_edges += 1

        elif len(faces) > 2:
            non_manifold_edges += 1

    print("\nTOPOLOGY TEST")
    print("-------------")
    print(f"Faces              : {len(face_edges)}")
    print(f"Unique edges       : {len(edge_faces)}")
    print(f"2-face shared      : {shared_edges}")
    print(f"Boundary edges     : {boundary_edges}")
    print(f"Non-manifold edges : {non_manifold_edges}")


if __name__ == "__main__":
    main()