from collections import defaultdict

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_VERTEX
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRep import BRep_Tool

from geometry.topology import build_topology_maps


STEP_FILE = "data/Part3.stp"

Z_TARGET = 22.0
Z_TOLERANCE = 1e-6


def get_edge_vertices(edge, vertex_map):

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

    return list(dict.fromkeys(vertices))


def get_point(vertex_map, vertex_id):

    vertex = vertex_map.FindKey(
        vertex_id
    )

    point = BRep_Tool.Pnt(vertex)

    return (
        point.X(),
        point.Y(),
        point.Z(),
    )


def is_z22_edge(edge, vertex_map):

    vertices = get_edge_vertices(
        edge,
        vertex_map,
    )

    if len(vertices) != 2:
        return False

    for vertex_id in vertices:

        _, _, z = get_point(
            vertex_map,
            vertex_id,
        )

        if abs(z - Z_TARGET) > Z_TOLERANCE:
            return False

    return True


def canonical_cycle(cycle):

    """
    Normalize a cycle so duplicate rotations/reversals
    can be detected.
    """

    cycle = list(cycle)

    variants = []

    n = len(cycle)

    for i in range(n):

        rotated = (
            cycle[i:] +
            cycle[:i]
        )

        variants.append(
            tuple(rotated)
        )

    reversed_cycle = list(
        reversed(cycle)
    )

    for i in range(n):

        rotated = (
            reversed_cycle[i:] +
            reversed_cycle[:i]
        )

        variants.append(
            tuple(rotated)
        )

    return min(variants)


def find_cycles(
    graph,
    max_depth=20,
):
    """
    Find simple cycles in an undirected graph.

    graph:
        vertex -> [(neighbor_vertex, edge_id), ...]
    """

    found = set()

    vertices = sorted(graph.keys())

    def dfs(
        start,
        current,
        path_vertices,
        path_edges,
    ):

        if len(path_edges) > max_depth:
            return

        for neighbor, edge_id in graph.get(
            current,
            [],
        ):

            # Close the cycle.
            if neighbor == start:

                if len(path_edges) >= 3:

                    cycle = canonical_cycle(
                        path_edges
                    )

                    found.add(cycle)

                continue

            # Avoid revisiting vertices.
            if neighbor in path_vertices:
                continue

            # Prevent cycles from being found
            # repeatedly from different starts.
            if neighbor < start:
                continue

            dfs(
                start,
                neighbor,
                path_vertices | {neighbor},
                path_edges + [edge_id],
            )

    for start in vertices:

        dfs(
            start,
            start,
            {start},
            [],
        )

    return sorted(
        found,
        key=lambda cycle: (
            len(cycle),
            cycle,
        ),
    )


def main():

    reader = STEPControl_Reader()

    if reader.ReadFile(
        STEP_FILE
    ) != IFSelect_RetDone:

        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    shape = reader.OneShape()

    (
        _,
        edge_map,
        vertex_map,
    ) = build_topology_maps(shape)

    # ---------------------------------------------------------
    # Collect all Z=22 edges
    # ---------------------------------------------------------

    z22_edges = []

    edge_vertices = {}

    for edge_id in range(
        1,
        edge_map.Size() + 1,
    ):

        edge = edge_map.FindKey(
            edge_id
        )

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
    # Build vertex graph
    # ---------------------------------------------------------

    graph = defaultdict(list)

    for edge_id in z22_edges:

        v1, v2 = edge_vertices[
            edge_id
        ]

        graph[v1].append(
            (v2, edge_id)
        )

        graph[v2].append(
            (v1, edge_id)
        )

    # ---------------------------------------------------------
    # Find cycles
    # ---------------------------------------------------------

    cycles = find_cycles(
        graph,
        max_depth=20,
    )

    # ---------------------------------------------------------
    # Report
    # ---------------------------------------------------------

    print("\nZ=22 CYCLE ANALYSIS")
    print("-------------------")

    print(
        f"Z=22 edges : "
        f"{len(z22_edges)}"
    )

    print(
        f"Cycles found: "
        f"{len(cycles)}"
    )

    print("\nCYCLES")
    print("------")

    for index, cycle in enumerate(
        cycles,
        start=1,
    ):

        print(
            f"\nCycle {index}"
        )

        print(
            f"Edges: {len(cycle)}"
        )

        print(
            f"IDs  : "
            f"{list(cycle)}"
        )

        # Collect vertices participating
        # in this cycle.
        cycle_vertices = set()

        for edge_id in cycle:

            for vertex_id in edge_vertices[
                edge_id
            ]:

                cycle_vertices.add(
                    vertex_id
                )

        print(
            f"Vertices: "
            f"{len(cycle_vertices)}"
        )

        points = []

        for vertex_id in cycle_vertices:

            points.append(
                get_point(
                    vertex_map,
                    vertex_id,
                )
            )

        xs = [
            p[0]
            for p in points
        ]

        ys = [
            p[1]
            for p in points
        ]

        print(
            f"X range: "
            f"{min(xs):.6f} "
            f"to "
            f"{max(xs):.6f}"
        )

        print(
            f"Y range: "
            f"{min(ys):.6f} "
            f"to "
            f"{max(ys):.6f}"
        )

        print(
            f"Z range: "
            f"{min(p[2] for p in points):.6f} "
            f"to "
            f"{max(p[2] for p in points):.6f}"
        )


if __name__ == "__main__":
    main()