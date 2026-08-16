import os
import sys
from collections import defaultdict

# ---------------------------------------------------------
# Project root
# ---------------------------------------------------------

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_EDGE, TopAbs_VERTEX
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRep import BRep_Tool

from geometry.topology import build_topology_maps


STEP_FILE = "data/Part3.stp"

# Vertices within this distance of one another in Z
# are considered to belong to the same candidate level.
Z_CLUSTER_TOLERANCE = 1e-5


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

    return list(
        dict.fromkeys(vertices)
    )


def get_vertex_point(vertex_map, vertex_id):

    vertex = vertex_map.FindKey(
        vertex_id
    )

    point = BRep_Tool.Pnt(vertex)

    return (
        point.X(),
        point.Y(),
        point.Z(),
    )


def collect_vertex_levels(
    vertex_map
):
    """
    Collect all unique Z coordinates from
    the STEP model's canonical vertices.
    """

    levels = []

    for vertex_id in range(
        1,
        vertex_map.Size() + 1,
    ):

        _, _, z = get_vertex_point(
            vertex_map,
            vertex_id,
        )

        levels.append(z)

    return levels


def cluster_levels(
    levels,
    tolerance
):
    """
    Cluster nearly identical Z coordinates.
    """

    levels = sorted(levels)

    if not levels:
        return []

    clusters = []

    current = [
        levels[0]
    ]

    for z in levels[1:]:

        if abs(
            z - current[-1]
        ) <= tolerance:

            current.append(z)

        else:

            clusters.append(
                current
            )

            current = [
                z
            ]

    clusters.append(
        current
    )

    result = []

    for cluster in clusters:

        result.append(
            {
                "z": sum(cluster)
                / len(cluster),

                "count": len(cluster),

                "min": min(cluster),

                "max": max(cluster),
            }
        )

    return result


def edges_at_z(
    edge_map,
    vertex_map,
    z
):
    """
    Find edges whose two endpoint vertices
    lie at approximately the requested Z.
    """

    result = []

    for edge_id in range(
        1,
        edge_map.Size() + 1,
    ):

        edge = edge_map.FindKey(
            edge_id
        )

        vertices = get_edge_vertices(
            edge,
            vertex_map,
        )

        if len(vertices) != 2:
            continue

        valid = True

        for vertex_id in vertices:

            _, _, vz = get_vertex_point(
                vertex_map,
                vertex_id,
            )

            if abs(
                vz - z
            ) > Z_CLUSTER_TOLERANCE:

                valid = False
                break

        if valid:

            result.append(
                edge_id
            )

    return result


def build_edge_graph(
    edge_ids,
    edge_map,
    vertex_map
):
    """
    Build vertex connectivity for a set
    of planar edges.
    """

    graph = defaultdict(list)

    edge_vertices = {}

    for edge_id in edge_ids:

        edge = edge_map.FindKey(
            edge_id
        )

        vertices = get_edge_vertices(
            edge,
            vertex_map,
        )

        if len(vertices) != 2:
            continue

        v1, v2 = vertices

        edge_vertices[
            edge_id
        ] = vertices

        graph[v1].append(
            (v2, edge_id)
        )

        graph[v2].append(
            (v1, edge_id)
        )

    return graph, edge_vertices


def count_connected_components(
    graph
):
    """
    Count connected components in an
    undirected vertex graph.
    """

    visited = set()

    components = []

    for start in graph:

        if start in visited:
            continue

        stack = [
            start
        ]

        visited.add(
            start
        )

        component = set()

        while stack:

            current = stack.pop()

            component.add(
                current
            )

            for neighbor, _ in graph[
                current
            ]:

                if neighbor not in visited:

                    visited.add(
                        neighbor
                    )

                    stack.append(
                        neighbor
                    )

        components.append(
            component
        )

    return components


def main():

    # =========================================================
    # LOAD STEP
    # =========================================================

    reader = STEPControl_Reader()

    if reader.ReadFile(
        STEP_FILE
    ) != IFSelect_RetDone:

        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    shape = reader.OneShape()

    # =========================================================
    # TOPOLOGY
    # =========================================================

    (
        _,
        edge_map,
        vertex_map,
    ) = build_topology_maps(
        shape
    )

    print(
        "\nPARTING PLANE CANDIDATE SCAN"
    )

    print(
        "-----------------------------"
    )

    print(
        f"Vertices : "
        f"{vertex_map.Size()}"
    )

    print(
        f"Edges    : "
        f"{edge_map.Size()}"
    )

    # =========================================================
    # Z LEVELS
    # =========================================================

    raw_levels = collect_vertex_levels(
        vertex_map
    )

    clusters = cluster_levels(
        raw_levels,
        Z_CLUSTER_TOLERANCE,
    )

    print(
        f"Unique Z levels : "
        f"{len(clusters)}"
    )

    # =========================================================
    # INSPECT EACH LEVEL
    # =========================================================

    candidates = []

    for cluster in clusters:

        z = cluster["z"]

        edge_ids = edges_at_z(
            edge_map,
            vertex_map,
            z,
        )

        if not edge_ids:
            continue

        graph, edge_vertices = (
            build_edge_graph(
                edge_ids,
                edge_map,
                vertex_map,
            )
        )

        components = (
            count_connected_components(
                graph
            )
        )

        endpoint_count = 0

        for vertex_id in graph:

            degree = len(
                graph[vertex_id]
            )

            if degree == 1:

                endpoint_count += 1

        candidates.append(
            {
                "z": z,

                "vertex_count":
                    cluster["count"],

                "edge_count":
                    len(edge_ids),

                "components":
                    len(components),

                "endpoints":
                    endpoint_count,

                "edge_ids":
                    edge_ids,
            }
        )

    # =========================================================
    # SORT
    # =========================================================

    candidates.sort(
        key=lambda item: (
            item["edge_count"],
            -item["endpoints"],
        ),
        reverse=True,
    )

    # =========================================================
    # OUTPUT
    # =========================================================

    print(
        "\nCANDIDATE Z LEVELS"
    )

    print(
        "------------------"
    )

    print(
        " Z          Edges   Components   Endpoints"
    )

    print(
        "-------------------------------------------"
    )

    for candidate in candidates:

        print(
            f"{candidate['z']:8.4f}   "
            f"{candidate['edge_count']:5d}   "
            f"{candidate['components']:10d}   "
            f"{candidate['endpoints']:9d}"
        )

    # =========================================================
    # TOP CANDIDATES
    # =========================================================

    print(
        "\nTOP CANDIDATE LEVELS"
    )

    print(
        "--------------------"
    )

    for index, candidate in enumerate(
        candidates[:15],
        start=1,
    ):

        print(
            f"\n{index}. "
            f"Z = "
            f"{candidate['z']:.6f}"
        )

        print(
            f"   Edges      : "
            f"{candidate['edge_count']}"
        )

        print(
            f"   Components : "
            f"{candidate['components']}"
        )

        print(
            f"   Endpoints  : "
            f"{candidate['endpoints']}"
        )

        if (
            candidate["z"] > 21.999
            and candidate["z"] < 22.001
        ):

            print(
                "   *** THIS IS THE PREVIOUS "
                "Z=22 DIAGNOSTIC LEVEL ***"
            )


if __name__ == "__main__":
    main()