from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_VERTEX
from OCC.Core.TopTools import TopTools_IndexedMapOfShape
from OCC.Core.TopExp import topexp


def get_edge_vertices(edge):
    """Return the vertices of an edge."""

    explorer = TopExp_Explorer(edge, TopAbs_VERTEX)

    vertices = []

    while explorer.More():
        vertices.append(explorer.Current())
        explorer.Next()

    return vertices


def count_chain_endpoints(edge_objects):
    """
    Count vertices that occur only once in a chain.

    0 endpoints -> closed chain
    2 endpoints -> open chain
    """

    vertex_map = TopTools_IndexedMapOfShape()

    for edge in edge_objects:
        for vertex in get_edge_vertices(edge):
            vertex_map.Add(vertex)

    counts = {}

    for edge in edge_objects:

        for vertex in get_edge_vertices(edge):

            vertex_id = vertex_map.FindIndex(vertex)

            counts[vertex_id] = counts.get(vertex_id, 0) + 1

    return sum(
        count == 1
        for count in counts.values()
    )