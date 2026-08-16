from pathlib import Path
import sys
from collections import Counter

# ---------------------------------------------------------
# PROJECT PATH
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# ---------------------------------------------------------
# OCC
# ---------------------------------------------------------

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone


# ---------------------------------------------------------
# PROJECT MODULES
# ---------------------------------------------------------

from analysis.edge_chains import build_edge_vertex_map
from geometry.parting_wire import build_parting_wire
from analysis.chain_points import order_chain_edges


# ---------------------------------------------------------
# INPUT
# ---------------------------------------------------------

STEP_FILE = PROJECT_ROOT / "data" / "Part3.stp"


# This is the currently identified dominant candidate.
# IMPORTANT:
# We are NOT adding Edge 36 here.
#
# The purpose of this test is to discover the missing
# closing edge automatically.
DOMINANT_EDGE_IDS = [
    920,
    914,
    919,
    886,
    921,
    96,
    833,
    811,
    832,
    815,
    834,
]


# ---------------------------------------------------------
# HELPERS
# ---------------------------------------------------------

def load_shape():
    reader = STEPControl_Reader()

    status = reader.ReadFile(str(STEP_FILE))

    if status != IFSelect_RetDone:
        raise RuntimeError("Failed to read STEP file.")

    reader.TransferRoots()

    return reader.OneShape()


def find_chain_endpoints(edge_ids, edge_vertices):
    """
    Find the two vertices that occur only once in the
    candidate edge chain.

    For an open chain:

        endpoint ---- chain ---- endpoint

    the two endpoint vertices have degree 1.
    """

    counts = Counter()

    for edge_id in edge_ids:

        vertices = edge_vertices[edge_id]

        for vertex_id in vertices:
            counts[vertex_id] += 1

    endpoints = sorted(
        vertex_id
        for vertex_id, count in counts.items()
        if count == 1
    )

    return endpoints, counts


def find_closing_edges(
    endpoint_a,
    endpoint_b,
    edge_vertices,
    all_edge_ids,
    excluded_edges,
):
    """
    Search the entire model for an edge whose two vertices
    connect the two endpoints of the open chain.
    """

    matches = []

    for edge_id in all_edge_ids:

        if edge_id in excluded_edges:
            continue

        vertices = edge_vertices[edge_id]

        if len(vertices) != 2:
            continue

        v1, v2 = vertices

        if (
            {v1, v2}
            == {endpoint_a, endpoint_b}
        ):
            matches.append(edge_id)

    return matches


def print_vertex(vertex_map, vertex_id, label=""):
    """
    Print coordinates of a vertex.
    """

    try:
        vertex = vertex_map.FindKey(vertex_id)
    except Exception:
        vertex = None

    if vertex is None:
        print(f"{label}V{vertex_id}: <vertex unavailable>")
        return

    try:
        from OCC.Core.BRep import BRep_Tool

        point = BRep_Tool.Pnt(vertex)

        print(
            f"{label}V{vertex_id}: "
            f"({point.X():.6f}, "
            f"{point.Y():.6f}, "
            f"{point.Z():.6f})"
        )

    except Exception:
        print(f"{label}V{vertex_id}: <coordinate unavailable>")


# ---------------------------------------------------------
# MAIN
# ---------------------------------------------------------

def main():

    shape = load_shape()

    edge_map, vertex_map, edge_vertices = (
        build_edge_vertex_map(shape)
    )

    all_edge_ids = list(edge_vertices.keys())

    print()
    print("PARTING LOOP COMPLETION TEST")
    print("--------------------------------")
    print(f"Total model edges : {len(all_edge_ids)}")
    print(
        f"Candidate edges   : "
        f"{len(DOMINANT_EDGE_IDS)}"
    )

    print()
    print("CURRENT DOMINANT CANDIDATE")
    print("--------------------------")
    print(DOMINANT_EDGE_IDS)

    # -----------------------------------------------------
    # FIND ENDPOINTS
    # -----------------------------------------------------

    endpoints, vertex_counts = find_chain_endpoints(
        DOMINANT_EDGE_IDS,
        edge_vertices,
    )

    print()
    print("CHAIN ENDPOINT ANALYSIS")
    print("-----------------------")

    print(
        f"Unique endpoint vertices : "
        f"{len(endpoints)}"
    )

    if len(endpoints) == 0:

        print("Status : CLOSED")
        print(
            "The candidate already forms a closed "
            "vertex chain."
        )

        return

    if len(endpoints) != 2:

        print(
            "Status : INVALID OPEN CHAIN"
        )

        print(
            f"Expected 2 endpoints, "
            f"found {len(endpoints)}"
        )

        print(
            f"Endpoints : {endpoints}"
        )

        return

    endpoint_a = endpoints[0]
    endpoint_b = endpoints[1]

    print(
        f"Endpoint A : V{endpoint_a}"
    )

    print(
        f"Endpoint B : V{endpoint_b}"
    )

    print()
    print("ENDPOINT COORDINATES")
    print("--------------------")

    print_vertex(
        vertex_map,
        endpoint_a,
        "  "
    )

    print_vertex(
        vertex_map,
        endpoint_b,
        "  "
    )

    # -----------------------------------------------------
    # SEARCH FOR CLOSING EDGE
    # -----------------------------------------------------

    closing_edges = find_closing_edges(
        endpoint_a,
        endpoint_b,
        edge_vertices,
        all_edge_ids,
        set(DOMINANT_EDGE_IDS),
    )

    print()
    print("CLOSING EDGE SEARCH")
    print("-------------------")

    if not closing_edges:

        print(
            "No existing edge directly connects "
            "the two endpoints."
        )

        print()
        print("STATUS")
        print("------")
        print("NO DIRECT CLOSURE FOUND")

        return

    print(
        f"Closing edges found : "
        f"{len(closing_edges)}"
    )

    for edge_id in closing_edges:

        vertices = edge_vertices[edge_id]

        print()
        print(
            f"EDGE {edge_id}"
        )

        print(
            f"  Vertices : {vertices}"
        )

        print_vertex(
            vertex_map,
            vertices[0],
            "  "
        )

        print_vertex(
            vertex_map,
            vertices[1],
            "  "
        )

    # -----------------------------------------------------
    # COMPLETE THE CHAIN
    # -----------------------------------------------------

    closing_edge = closing_edges[0]

    completed_edge_ids = (
        DOMINANT_EDGE_IDS
        + [closing_edge]
    )

    print()
    print("COMPLETED CANDIDATE")
    print("------------------")

    print(
        f"Original edge count : "
        f"{len(DOMINANT_EDGE_IDS)}"
    )

    print(
        f"Closing edge        : "
        f"{closing_edge}"
    )

    print(
        f"Completed edge count: "
        f"{len(completed_edge_ids)}"
    )

    print()
    print(
        f"Completed IDs : "
        f"{completed_edge_ids}"
    )

    # -----------------------------------------------------
    # ORDER COMPLETED EDGES
    # -----------------------------------------------------

    edge_objects = [
        edge_map.FindKey(edge_id)
        for edge_id in completed_edge_ids
    ]

    ordered_edges = order_chain_edges(
        edge_objects,
        vertex_map,
    )

    # -----------------------------------------------------
    # BUILD B-REP WIRE
    # -----------------------------------------------------

    print()
    print("WIRE CONSTRUCTION")
    print("-----------------")

    try:

        wire = build_parting_wire(
            ordered_edges
        )

        print(
            "Wire construction : SUCCESS"
        )

        print(
            f"Wire null         : "
            f"{wire.IsNull()}"
        )

        print(
            f"Wire closed       : "
            f"{wire.Closed()}"
        )

        print(
            f"Ordered edges     : "
            f"{len(ordered_edges)}"
        )

    except Exception as exc:

        print(
            "Wire construction : FAILED"
        )

        print(
            f"Error : {exc}"
        )

        return

    # -----------------------------------------------------
    # FINAL STATUS
    # -----------------------------------------------------

    print()
    print("FINAL RESULT")
    print("------------")

    if wire.Closed():

        print(
            "STATUS : CLOSED PARTING LOOP"
        )

        print(
            f"Missing edge automatically found : "
            f"{closing_edge}"
        )

    else:

        print(
            "STATUS : WIRE STILL OPEN"
        )


# ---------------------------------------------------------
# ENTRY POINT
# ---------------------------------------------------------

if __name__ == "__main__":
    main()