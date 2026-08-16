from OCC.Core.BRep import BRep_Tool
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_VERTEX
from OCC.Core.TopTools import TopTools_IndexedMapOfShape
from OCC.Core.TopExp import topexp


def get_edge_vertex_ids(edge, vertex_map):
    explorer = TopExp_Explorer(edge, TopAbs_VERTEX)

    vertices = []

    while explorer.More():
        vertex = explorer.Current()
        vertex_id = vertex_map.FindIndex(vertex)

        if vertex_id > 0:
            vertices.append(vertex_id)

        explorer.Next()

    return vertices


def get_vertex_point(vertex):
    point = BRep_Tool.Pnt(vertex)

    return (
        point.X(),
        point.Y(),
        point.Z(),
    )


def order_chain_edges(edge_objects, vertex_map):
    """
    Order edges using exact OpenCascade vertex IDs.
    """

    if not edge_objects:
        return []

    remaining = list(edge_objects)

    ordered = [remaining.pop(0)]

    first_vertices = get_edge_vertex_ids(
        ordered[0],
        vertex_map,
    )

    if len(first_vertices) < 2:
        return ordered

    current_vertex = first_vertices[-1]

    while remaining:

        found_index = None

        for i, edge in enumerate(remaining):

            vertices = get_edge_vertex_ids(
                edge,
                vertex_map,
            )

            if len(vertices) < 2:
                continue

            if vertices[0] == current_vertex:
                current_vertex = vertices[1]
                found_index = i
                break

            if vertices[1] == current_vertex:
                current_vertex = vertices[0]
                found_index = i
                break

        if found_index is None:
            break

        ordered.append(remaining.pop(found_index))

    return ordered


def get_ordered_chain_points(edge_objects, vertex_map):
    """
    Return unique points following the actual edge connectivity.
    """

    ordered_edges = order_chain_edges(
        edge_objects,
        vertex_map,
    )

    points = []
    vertex_ids = []

    for edge in ordered_edges:

        vertices = get_edge_vertex_ids(
            edge,
            vertex_map,
        )

        if len(vertices) < 2:
            continue

        start_id = vertices[0]
        end_id = vertices[1]

        if not vertex_ids:
            vertex_ids.append(start_id)
            vertex_ids.append(end_id)

        elif vertex_ids[-1] == start_id:
            vertex_ids.append(end_id)

        elif vertex_ids[-1] == end_id:
            vertex_ids.append(start_id)

    for vertex_id in vertex_ids:

        vertex = vertex_map.FindKey(vertex_id)

        points.append(
            get_vertex_point(vertex)
        )

    return points