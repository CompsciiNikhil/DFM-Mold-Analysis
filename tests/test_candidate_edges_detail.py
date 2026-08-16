from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE, TopAbs_EDGE
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRep import BRep_Tool
from OCC.Core.BRepGProp import brepgprop_LinearProperties
from OCC.Core.GProp import GProp_GProps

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


STEP_FILE = "data/Part3.stp"


def get_edge_vertices(edge, vertex_map):
    """
    Return the canonical vertex IDs belonging to an edge.
    """

    explorer = TopExp_Explorer(
        edge,
        TopAbs_EDGE,
    )

    # The above explorer is not what we want for vertices.
    # Use a direct vertex explorer below.
    from OCC.Core.TopAbs import TopAbs_VERTEX

    explorer = TopExp_Explorer(
        edge,
        TopAbs_VERTEX,
    )

    vertices = []

    while explorer.More():

        vertex = explorer.Current()

        vertex_id = vertex_map.FindIndex(vertex)

        if vertex_id > 0:
            vertices.append(vertex_id)

        explorer.Next()

    return list(dict.fromkeys(vertices))


def get_vertex_point(vertex):
    """
    Return the XYZ coordinates of a TopoDS_Vertex.
    """

    point = BRep_Tool.Pnt(vertex)

    return (
        point.X(),
        point.Y(),
        point.Z(),
    )


def get_edge_length(edge):
    """
    Calculate the geometric length of an edge.
    """

    props = GProp_GProps()

    brepgprop_LinearProperties(
        edge,
        props,
    )

    return props.Mass()


def classify_all_faces(shape, direction):
    """
    Classify every face using sampled surface normals.
    """

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    classifications = {}

    face_id = 0

    while explorer.More():

        face = explorer.Current()

        face_id += 1

        normals = sample_face_normals(
            face,
            3,
            3,
        )

        classifications[face_id] = (
            classify_face_normals(
                normals,
                direction,
            )
        )

        explorer.Next()

    return classifications


def main():

    # ---------------------------------------------------------
    # Load STEP
    # ---------------------------------------------------------

    reader = STEPControl_Reader()

    if reader.ReadFile(STEP_FILE) != IFSelect_RetDone:
        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    shape = reader.OneShape()

    # ---------------------------------------------------------
    # Official mold direction
    # ---------------------------------------------------------

    direction = get_mold_direction()

    # ---------------------------------------------------------
    # Canonical topology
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
    # Face classification
    # ---------------------------------------------------------

    face_classifications = (
        classify_all_faces(
            shape,
            direction,
        )
    )

    # ---------------------------------------------------------
    # Candidate parting edges
    # ---------------------------------------------------------

    candidate_edges = (
        find_candidate_parting_edges(
            face_edges,
            edge_faces,
            face_classifications,
        )
    )

    # ---------------------------------------------------------
    # Detailed inspection
    # ---------------------------------------------------------

    print("\nCANDIDATE PARTING EDGE DETAILS")
    print("------------------------------")

    print(
        f"Mold direction : "
        f"[{direction[0]:.6f}, "
        f"{direction[1]:.6f}, "
        f"{direction[2]:.6f}]"
    )

    print(
        f"Candidate edges: "
        f"{len(candidate_edges)}"
    )

    print()

    for index, edge_id in enumerate(
        candidate_edges,
        start=1,
    ):

        edge = edge_map.FindKey(edge_id)

        vertices = get_edge_vertices(
            edge,
            vertex_map,
        )

        length = get_edge_length(edge)

        adjacent_faces = edge_faces.get(
            edge_id,
            [],
        )

        print(
            f"EDGE {index:02d}"
        )

        print(
            f"  Edge ID       : {edge_id}"
        )

        print(
            f"  Length        : {length:.6f}"
        )

        print(
            f"  Vertex IDs    : {vertices}"
        )

        for vertex_id in vertices:

            vertex = vertex_map.FindKey(
                vertex_id
            )

            x, y, z = get_vertex_point(
                vertex
            )

            print(
                f"    V{vertex_id:03d}        : "
                f"({x: .6f}, "
                f"{y: .6f}, "
                f"{z: .6f})"
            )

        print(
            f"  Adjacent faces: "
            f"{adjacent_faces}"
        )

        for face_id in adjacent_faces:

            classification = (
                face_classifications.get(
                    face_id,
                    0,
                )
            )

            print(
                f"    Face {face_id:03d}"
                f" classification: "
                f"{classification:+d}"
            )

        print()

    # ---------------------------------------------------------
    # Summary
    # ---------------------------------------------------------

    print("SUMMARY")
    print("-------")

    classification_counts = {
        1: 0,
        0: 0,
        -1: 0,
    }

    for value in face_classifications.values():
        classification_counts[value] += 1

    print(
        f"Accessible faces : "
        f"{classification_counts[1]}"
    )

    print(
        f"Neutral faces    : "
        f"{classification_counts[0]}"
    )

    print(
        f"Opposite faces   : "
        f"{classification_counts[-1]}"
    )

    print(
        f"Candidate edges  : "
        f"{len(candidate_edges)}"
    )


if __name__ == "__main__":
    main()