from collections import defaultdict, deque

from OCC.Core.TopAbs import TopAbs_VERTEX, TopAbs_EDGE
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopTools import TopTools_IndexedMapOfShape
from OCC.Core.TopExp import topexp


def build_edge_vertex_map(
    shape,
    edge_map=None,
    vertex_map=None,
):
    """
    Build edge-to-vertex connectivity.

    If edge_map and vertex_map are supplied, those maps
    are used directly. This ensures that edge IDs remain
    consistent with the topology stage.
    """

    if edge_map is None:
        edge_map = TopTools_IndexedMapOfShape()

        topexp.MapShapes(
            shape,
            TopAbs_EDGE,
            edge_map,
        )

    if vertex_map is None:
        vertex_map = TopTools_IndexedMapOfShape()

        topexp.MapShapes(
            shape,
            TopAbs_VERTEX,
            vertex_map,
        )

    edge_vertices = {}

    for edge_id in range(
        1,
        edge_map.Size() + 1,
    ):

        edge = edge_map.FindKey(edge_id)

        explorer = TopExp_Explorer(
            edge,
            TopAbs_VERTEX,
        )

        vertices = []

        while explorer.More():

            vertex = explorer.Current()

            vertex_id = vertex_map.FindIndex(
                vertex
            )

            if vertex_id > 0:
                vertices.append(vertex_id)

            explorer.Next()

        # Remove duplicate vertex IDs while
        # preserving order.
        vertices = list(
            dict.fromkeys(vertices)
        )

        edge_vertices[edge_id] = vertices

    return (
        edge_map,
        vertex_map,
        edge_vertices,
    )


def group_edges_by_vertices(
    candidate_edges,
    edge_vertices,
):
    """
    Group candidate edges using exact shared vertices.
    """

    vertex_to_edges = defaultdict(list)

    for edge_id in candidate_edges:

        vertices = edge_vertices.get(
            edge_id,
            [],
        )

        for vertex_id in vertices:
            vertex_to_edges[vertex_id].append(
                edge_id
            )

    adjacency = defaultdict(set)

    for edges in vertex_to_edges.values():

        for edge_a in edges:

            for edge_b in edges:

                if edge_a != edge_b:
                    adjacency[edge_a].add(
                        edge_b
                    )

    visited = set()
    chains = []

    for edge_id in candidate_edges:

        if edge_id in visited:
            continue

        component = []

        queue = deque([edge_id])

        visited.add(edge_id)

        while queue:

            current = queue.popleft()

            component.append(current)

            for neighbor in adjacency.get(
                current,
                set(),
            ):

                if neighbor not in visited:

                    visited.add(neighbor)

                    queue.append(
                        neighbor
                    )

        chains.append(component)

    chains.sort(
        key=len,
        reverse=True,
    )

    return chains