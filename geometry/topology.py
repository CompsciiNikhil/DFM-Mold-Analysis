from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_FACE, TopAbs_EDGE
from OCC.Core.TopTools import TopTools_IndexedMapOfShape
from OCC.Core.TopExp import topexp


def get_face_edges(face):
    """Return all topological edges belonging to a face."""

    edges = []

    explorer = TopExp_Explorer(
        face,
        TopAbs_EDGE,
    )

    while explorer.More():
        edges.append(explorer.Current())
        explorer.Next()

    return edges


def build_topology_maps(shape):
    """
    Build the canonical OpenCascade topology maps.

    Returns:
        face_map
        edge_map
        vertex_map
    """

    face_map = TopTools_IndexedMapOfShape()
    edge_map = TopTools_IndexedMapOfShape()
    vertex_map = TopTools_IndexedMapOfShape()

    topexp.MapShapes(
        shape,
        TopAbs_FACE,
        face_map,
    )

    topexp.MapShapes(
        shape,
        TopAbs_EDGE,
        edge_map,
    )

    from OCC.Core.TopAbs import TopAbs_VERTEX

    topexp.MapShapes(
        shape,
        TopAbs_VERTEX,
        vertex_map,
    )

    return (
        face_map,
        edge_map,
        vertex_map,
    )


def build_face_edge_adjacency(shape):
    """
    Build face-edge and edge-face adjacency.

    This function intentionally keeps its original
    two-value return interface so existing code does
    not break.

    Use build_topology_maps(shape) when canonical
    topology maps are required downstream.
    """

    face_map, edge_map, _ = build_topology_maps(shape)

    face_edges = {}
    edge_faces = {}

    for face_id in range(
        1,
        face_map.Size() + 1,
    ):

        face = face_map.FindKey(face_id)

        edges = get_face_edges(face)

        edge_ids = []

        for edge in edges:

            edge_id = edge_map.FindIndex(edge)

            if edge_id <= 0:
                continue

            edge_ids.append(edge_id)

            if edge_id not in edge_faces:
                edge_faces[edge_id] = []

            if face_id not in edge_faces[edge_id]:
                edge_faces[edge_id].append(face_id)

        face_edges[face_id] = edge_ids

    return face_edges, edge_faces