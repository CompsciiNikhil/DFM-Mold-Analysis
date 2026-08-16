from collections import defaultdict, deque


def build_edge_connectivity(edge_faces, candidate_edges):
    """
    Build connectivity between candidate edges.

    Two candidate edges are connected if they share a face.
    """

    candidate_set = set(candidate_edges)

    face_to_edges = defaultdict(list)

    for edge_id in candidate_edges:
        for face_id in edge_faces.get(edge_id, []):
            face_to_edges[face_id].append(edge_id)

    adjacency = defaultdict(set)

    for edges in face_to_edges.values():

        for edge_a in edges:
            for edge_b in edges:

                if edge_a != edge_b:
                    adjacency[edge_a].add(edge_b)

    return adjacency


def group_connected_edges(edge_faces, candidate_edges):
    """
    Group candidate edges into connected components.
    """

    adjacency = build_edge_connectivity(
        edge_faces,
        candidate_edges,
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

            for neighbor in adjacency[current]:

                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)

        chains.append(component)

    chains.sort(
        key=len,
        reverse=True,
    )

    return chains