from collections import defaultdict, deque

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_EDGE, TopAbs_VERTEX
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRep import BRep_Tool

from geometry.topology import build_topology_maps


STEP_FILE = "data/Part3.stp"

Z_TARGET = 22.0
Z_TOLERANCE = 1e-6


def get_edge_vertices(edge, vertex_map):
    """Return canonical vertex IDs belonging to an edge."""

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

    return list(dict.fromkeys(vertex_ids))


def get_vertex_point(vertex):
    """Return XYZ coordinates of a vertex."""

    point = BRep_Tool.Pnt(vertex)

    return (
        point.X(),
        point.Y(),
        point.Z(),
    )


def is_z22_edge(edge, vertex_map):
    """
    Return True if all vertices of the edge lie
    on Z = 22 within tolerance.
    """

    vertex_ids = get_edge_vertices(
        edge,
        vertex_map,
    )

    if len(vertex_ids) < 2:
        return False

    for vertex_id in vertex_ids:

        vertex = vertex_map.FindKey(
            vertex_id
        )

        _, _, z = get_vertex_point(vertex)

        if abs(z - Z_TARGET) > Z_TOLERANCE:
            return False

    return True


def edge_length_xy(edge, vertex_map):
    """
    Calculate straight-line XY distance between
    the two edge vertices.

    This is only a reporting metric.
    """

    vertex_ids = get_edge_vertices(
        edge,
        vertex_map,
    )

    if len(vertex_ids) != 2:
        return 0.0

    p1 = get_vertex_point(
        vertex_map.FindKey(vertex_ids[0])
    )

    p2 = get_vertex_point(
        vertex_map.FindKey(vertex_ids[1])
    )

    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]

    return (dx * dx + dy * dy) ** 0.5


def group_edges_by_vertices(
    edge_ids,
    edge_vertices,
):
    """
    Group edges into connected components using
    shared vertex IDs.
    """

    vertex_to_edges = defaultdict(list)

    for edge_id in edge_ids:

        for vertex_id in edge_vertices[edge_id]:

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
    components = []

    for edge_id in edge_ids:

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

        components.append(component)

    components.sort(
        key=len,
        reverse=True,
    )

    return components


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
    # Canonical topology
    # ---------------------------------------------------------

    (
        face_map,
        edge_map,
        vertex_map,
    ) = build_topology_maps(shape)

    # ---------------------------------------------------------
    # Find all Z=22 edges
    # ---------------------------------------------------------

    z22_edges = []
    edge_vertices = {}

    for edge_id in range(
        1,
        edge_map.Size() + 1,
    ):

        edge = edge_map.FindKey(edge_id)

        if not is_z22_edge(
            edge,
            vertex_map,
        ):
            continue

        vertices = get_edge_vertices(
            edge,
            vertex_map,
        )

        z22_edges.append(edge_id)

        edge_vertices[edge_id] = vertices

    # ---------------------------------------------------------
    # Group connected edges
    # ---------------------------------------------------------

    components = group_edges_by_vertices(
        z22_edges,
        edge_vertices,
    )

    # ---------------------------------------------------------
    # Report
    # ---------------------------------------------------------

    print("\nZ=22 BOUNDARY INSPECTION")
    print("------------------------")

    print(
        f"Target Z       : {Z_TARGET:.6f}"
    )

    print(
        f"Tolerance       : {Z_TOLERANCE:.6f}"
    )

    print(
        f"Z=22 edges      : {len(z22_edges)}"
    )

    print(
        f"Connected groups: {len(components)}"
    )

    print("\nGROUPS")
    print("------")

    for group_index, component in enumerate(
        components,
        start=1,
    ):

        print(
            f"\nGROUP {group_index}"
        )

        print(
            f"Edges: {len(component)}"
        )

        for edge_id in component:

            edge = edge_map.FindKey(
                edge_id
            )

            vertices = edge_vertices[
                edge_id
            ]

            print(
                f"  Edge {edge_id}: "
                f"vertices={vertices} "
                f"XY-length="
                f"{edge_length_xy(edge, vertex_map):.6f}"
            )

            for vertex_id in vertices:

                vertex = vertex_map.FindKey(
                    vertex_id
                )

                x, y, z = get_vertex_point(
                    vertex
                )

                print(
                    f"      V{vertex_id}: "
                    f"({x:.6f}, "
                    f"{y:.6f}, "
                    f"{z:.6f})"
                )

    # ---------------------------------------------------------
    # Closure check
    # ---------------------------------------------------------

    print("\nCLOSURE SUMMARY")
    print("----------------")

    for group_index, component in enumerate(
        components,
        start=1,
    ):

        degree = defaultdict(int)

        for edge_id in component:

            for vertex_id in edge_vertices[
                edge_id
            ]:

                degree[vertex_id] += 1

        endpoints = [
            vertex_id
            for vertex_id, count in degree.items()
            if count == 1
        ]

        print(
            f"Group {group_index}: "
            f"{len(component)} edges, "
            f"{len(endpoints)} endpoints"
        )

        if len(endpoints) == 0:
            print("  Status: CLOSED")
        else:
            print("  Status: OPEN")


if __name__ == "__main__":
    main()