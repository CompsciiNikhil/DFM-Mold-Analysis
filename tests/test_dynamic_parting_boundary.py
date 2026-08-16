"""
Dynamic Parting Boundary Discovery

Goal:
    Dynamically discover the dominant parting boundary from the STEP model.

Pipeline:
    STEP
      -> mold direction
      -> face classification
      -> candidate parting edges
      -> connected components
      -> dominant component
      -> endpoint detection
      -> automatic closing-edge search
      -> closed wire validation

This is a TEST/DIAGNOSTIC script.
It does NOT modify production code.
"""

from pathlib import Path
import sys
from collections import defaultdict

# ------------------------------------------------------------
# PROJECT ROOT
# ------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


# ------------------------------------------------------------
# pythonOCC
# ------------------------------------------------------------

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone

from OCC.Core.TopAbs import (
    TopAbs_FACE,
    TopAbs_EDGE,
    TopAbs_VERTEX,
)

from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopoDS import topods

from OCC.Core.BRep import BRep_Tool
from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeWire


# ------------------------------------------------------------
# PROJECT MODULES
# ------------------------------------------------------------

from geometry.topology import build_face_edge_adjacency
from geometry.normal_sampler import sample_face_normals

from analysis.parting_edges import (
    classify_face_normals,
    find_candidate_parting_edges,
)

from analysis.edge_chains import (
    build_edge_vertex_map,
)


# ------------------------------------------------------------
# CONFIGURATION
# ------------------------------------------------------------

STEP_FILE = (
    PROJECT_ROOT
    / "data"
    / "Part3.stp"
)

MOLD_DIRECTION = [
    0.0,
    0.0,
    1.0,
]

# Distance tolerance for matching vertices.
VERTEX_TOLERANCE = 1e-6


# ------------------------------------------------------------
# STEP LOADING
# ------------------------------------------------------------

def load_step():

    reader = STEPControl_Reader()

    status = reader.ReadFile(str(STEP_FILE))

    if status != IFSelect_RetDone:
        raise RuntimeError(
            f"Could not read STEP file:\n{STEP_FILE}"
        )

    reader.TransferRoots()

    return reader.OneShape()


# ------------------------------------------------------------
# FACE CLASSIFICATION
# ------------------------------------------------------------

def classify_faces(shape):

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    classifications = {}

    face_id = 0

    while explorer.More():

        face = topods.Face(explorer.Current())

        face_id += 1

        normals = sample_face_normals(
            face,
            3,
            3,
        )

        classifications[face_id] = classify_face_normals(
            normals,
            MOLD_DIRECTION,
        )

        explorer.Next()

    return classifications


# ------------------------------------------------------------
# EDGE -> VERTICES
# ------------------------------------------------------------

def get_edge_vertices(edge):

    vertices = []

    explorer = TopExp_Explorer(
        edge,
        TopAbs_VERTEX,
    )

    while explorer.More():

        vertex = topods.Vertex(
            explorer.Current()
        )

        vertices.append(vertex)

        explorer.Next()

    return vertices


# ------------------------------------------------------------
# VERTEX ID MAP
# ------------------------------------------------------------

def build_vertex_id_map(shape):

    vertex_map = {}

    explorer = TopExp_Explorer(
        shape,
        TopAbs_VERTEX,
    )

    vertex_id = 0

    while explorer.More():

        vertex = topods.Vertex(
            explorer.Current()
        )

        vertex_id += 1

        vertex_map[vertex.__hash__()] = vertex_id

        explorer.Next()

    return vertex_map


# ------------------------------------------------------------
# STABLE VERTEX IDENTIFICATION
# ------------------------------------------------------------

def vertex_key(vertex):

    point = BRep_Tool.Pnt(vertex)

    return (
        round(point.X(), 6),
        round(point.Y(), 6),
        round(point.Z(), 6),
    )


def edge_vertex_keys(edge):

    vertices = get_edge_vertices(edge)

    return [
        vertex_key(v)
        for v in vertices
    ]


# ------------------------------------------------------------
# BUILD EDGE OBJECT MAP
# ------------------------------------------------------------

def build_edge_object_map(shape):

    edge_map = {}

    explorer = TopExp_Explorer(
        shape,
        TopAbs_EDGE,
    )

    edge_id = 0

    while explorer.More():

        edge = topods.Edge(
            explorer.Current()
        )

        edge_id += 1

        edge_map[edge_id] = edge

        explorer.Next()

    return edge_map


# ------------------------------------------------------------
# BUILD EDGE-VERTEX MAP
# ------------------------------------------------------------

def build_candidate_vertex_graph(
    candidate_edges,
    edge_map,
):

    vertex_to_edges = defaultdict(list)

    edge_vertices = {}

    for edge_id in candidate_edges:

        edge = edge_map[edge_id]

        vertices = edge_vertex_keys(edge)

        edge_vertices[edge_id] = vertices

        for vertex in vertices:

            vertex_to_edges[vertex].append(
                edge_id
            )

    return vertex_to_edges, edge_vertices


# ------------------------------------------------------------
# CONNECTED COMPONENTS
# ------------------------------------------------------------

def find_components(
    candidate_edges,
    edge_vertices,
):

    vertex_to_edges = defaultdict(list)

    for edge_id in candidate_edges:

        for vertex in edge_vertices[edge_id]:

            vertex_to_edges[vertex].append(
                edge_id
            )

    visited = set()

    components = []

    for start_edge in candidate_edges:

        if start_edge in visited:
            continue

        component = []

        stack = [start_edge]

        visited.add(start_edge)

        while stack:

            current = stack.pop()

            component.append(current)

            for vertex in edge_vertices[current]:

                for neighbour in vertex_to_edges[vertex]:

                    if neighbour not in visited:

                        visited.add(neighbour)

                        stack.append(
                            neighbour
                        )

        components.append(component)

    components.sort(
        key=len,
        reverse=True,
    )

    return components


# ------------------------------------------------------------
# COMPONENT ENDPOINTS
# ------------------------------------------------------------

def component_endpoints(
    component,
    edge_vertices,
):

    vertex_count = defaultdict(int)

    for edge_id in component:

        for vertex in edge_vertices[edge_id]:

            vertex_count[vertex] += 1

    endpoints = [
        vertex
        for vertex, count in vertex_count.items()
        if count == 1
    ]

    return endpoints


# ------------------------------------------------------------
# EDGE LENGTH
# ------------------------------------------------------------

def edge_length(edge):

    from OCC.Core.GProp import GProp_GProps
    from OCC.Core.BRepGProp import brepgprop

    props = GProp_GProps()

    brepgprop.LinearProperties(
        edge,
        props,
    )

    return props.Mass()


# ------------------------------------------------------------
# COMPONENT LENGTH
# ------------------------------------------------------------

def component_length(
    component,
    edge_map,
):

    return sum(
        edge_length(edge_map[e])
        for e in component
    )


# ------------------------------------------------------------
# FIND EDGE BETWEEN TWO ENDPOINTS
# ------------------------------------------------------------

def find_closing_edges(
    shape,
    endpoint_a,
    endpoint_b,
    existing_edges,
):

    candidates = []

    explorer = TopExp_Explorer(
        shape,
        TopAbs_EDGE,
    )

    edge_id = 0

    while explorer.More():

        edge = topods.Edge(
            explorer.Current()
        )

        edge_id += 1

        if edge_id in existing_edges:

            explorer.Next()
            continue

        vertices = edge_vertex_keys(edge)

        if len(vertices) != 2:

            explorer.Next()
            continue

        vertex_set = set(vertices)

        target_set = {
            endpoint_a,
            endpoint_b,
        }

        if vertex_set == target_set:

            candidates.append(
                (
                    edge_id,
                    edge,
                )
            )

        explorer.Next()

    return candidates


# ------------------------------------------------------------
# ORDER EDGES
# ------------------------------------------------------------

def order_component_edges(
    component,
    edge_vertices,
):

    if not component:

        return []

    adjacency = defaultdict(list)

    for edge_id in component:

        v1, v2 = edge_vertices[edge_id]

        adjacency[v1].append(edge_id)
        adjacency[v2].append(edge_id)

    # Find an endpoint if the chain is open.
    start_vertex = None

    for vertex, edges in adjacency.items():

        if len(edges) == 1:

            start_vertex = vertex
            break

    # Closed loop: choose any vertex.
    if start_vertex is None:

        start_vertex = next(
            iter(adjacency)
        )

    ordered = []

    used = set()

    current_vertex = start_vertex

    while True:

        possible = [
            e
            for e in adjacency[current_vertex]
            if e not in used
        ]

        if not possible:
            break

        edge_id = possible[0]

        ordered.append(edge_id)

        used.add(edge_id)

        v1, v2 = edge_vertices[edge_id]

        if v1 == current_vertex:
            current_vertex = v2
        else:
            current_vertex = v1

    return ordered


# ------------------------------------------------------------
# BUILD WIRE
# ------------------------------------------------------------

def build_wire(
    ordered_edges,
    edge_map,
):

    builder = BRepBuilderAPI_MakeWire()

    for edge_id in ordered_edges:

        builder.Add(
            edge_map[edge_id]
        )

    if not builder.IsDone():

        return None

    return builder.Wire()


# ------------------------------------------------------------
# MAIN
# ------------------------------------------------------------

def main():

    print()
    print("DYNAMIC PARTING BOUNDARY TEST")
    print("--------------------------------")

    # --------------------------------------------------------
    # LOAD MODEL
    # --------------------------------------------------------

    shape = load_step()

    # Count faces
    face_explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    face_count = 0

    while face_explorer.More():

        face_count += 1

        face_explorer.Next()

    print(f"STEP file : {STEP_FILE.name}")
    print(f"Faces     : {face_count}")

    print()
    print("MOLD DIRECTION")
    print("--------------")
    print(
        f"[{MOLD_DIRECTION[0]}, "
        f"{MOLD_DIRECTION[1]}, "
        f"{MOLD_DIRECTION[2]}]"
    )

    # --------------------------------------------------------
    # FACE CLASSIFICATION
    # --------------------------------------------------------

    classifications = classify_faces(
        shape
    )

    print()
    print("FACE CLASSIFICATION")
    print("-------------------")

    positive = sum(
        1
        for c in classifications.values()
        if c == 1
    )

    negative = sum(
        1
        for c in classifications.values()
        if c == -1
    )

    neutral = sum(
        1
        for c in classifications.values()
        if c == 0
    )

    print(f"+1 faces : {positive}")
    print(f"-1 faces : {negative}")
    print(f" 0 faces : {neutral}")

    # --------------------------------------------------------
    # TOPOLOGY
    # --------------------------------------------------------

    face_edges, edge_faces = (
        build_face_edge_adjacency(shape)
    )

    # --------------------------------------------------------
    # CANDIDATE PARTING EDGES
    # --------------------------------------------------------

    candidate_edges = find_candidate_parting_edges(
        face_edges,
        edge_faces,
        classifications,
    )

    print()
    print("PARTING EDGE DISCOVERY")
    print("----------------------")
    print(
        f"Candidate edges : "
        f"{len(candidate_edges)}"
    )

    # --------------------------------------------------------
    # EDGE OBJECT MAP
    # --------------------------------------------------------

    edge_map = build_edge_object_map(
        shape
    )

    # --------------------------------------------------------
    # EDGE VERTICES
    # --------------------------------------------------------

    edge_vertices = {}

    for edge_id in candidate_edges:

        edge_vertices[edge_id] = (
            edge_vertex_keys(
                edge_map[edge_id]
            )
        )

    # --------------------------------------------------------
    # COMPONENTS
    # --------------------------------------------------------

    components = find_components(
        candidate_edges,
        edge_vertices,
    )

    print()
    print("CONNECTED PARTING COMPONENTS")
    print("----------------------------")

    for index, component in enumerate(
        components,
        start=1,
    ):

        endpoints = component_endpoints(
            component,
            edge_vertices,
        )

        length = component_length(
            component,
            edge_map,
        )

        print()
        print(
            f"Component {index}"
        )

        print(
            f"  Edges     : {len(component)}"
        )

        print(
            f"  Length    : {length:.6f}"
        )

        print(
            f"  Endpoints : {len(endpoints)}"
        )

        print(
            f"  IDs       : {sorted(component)}"
        )

    if not components:

        print()
        print("STATUS")
        print("------")
        print(
            "NO PARTING BOUNDARY FOUND"
        )

        return

    # --------------------------------------------------------
    # SELECT DOMINANT COMPONENT
    # --------------------------------------------------------

    #
    # Important:
    #
    # We prefer an open component over an already
    # closed component when one exists.
    #
    # This prevents a random perfectly symmetric closed
    # planar face from winning merely because it is closed.
    #

    open_components = []

    for component in components:

        endpoints = component_endpoints(
            component,
            edge_vertices,
        )

        if len(endpoints) == 2:

            open_components.append(
                component
            )

    if open_components:

        selected = max(
            open_components,
            key=lambda c: (
                len(c),
                component_length(
                    c,
                    edge_map,
                ),
            ),
        )

    else:

        selected = components[0]

    selected_endpoints = component_endpoints(
        selected,
        edge_vertices,
    )

    print()
    print("SELECTED DYNAMIC COMPONENT")
    print("--------------------------")

    print(
        f"Edges     : {len(selected)}"
    )

    print(
        f"Length    : "
        f"{component_length(selected, edge_map):.6f}"
    )

    print(
        f"Endpoints : "
        f"{len(selected_endpoints)}"
    )

    print(
        f"Edge IDs  : {sorted(selected)}"
    )

    # --------------------------------------------------------
    # ALREADY CLOSED?
    # --------------------------------------------------------

    if len(selected_endpoints) == 0:

        print()
        print("STATUS")
        print("------")
        print(
            "SELECTED COMPONENT IS ALREADY CLOSED"
        )

        ordered = order_component_edges(
            selected,
            edge_vertices,
        )

        wire = build_wire(
            ordered,
            edge_map,
        )

        if wire is not None:

            print(
                f"Wire closed : "
                f"{wire.Closed()}"
            )

        return

    # --------------------------------------------------------
    # WRONG TOPOLOGY CHECK
    # --------------------------------------------------------

    if len(selected_endpoints) != 2:

        print()
        print("STATUS")
        print("------")
        print(
            "COMPONENT HAS MORE THAN "
            "TWO ENDPOINTS"
        )

        print(
            "Automatic closure skipped."
        )

        return

    # --------------------------------------------------------
    # PRINT ENDPOINTS
    # --------------------------------------------------------

    endpoint_a = selected_endpoints[0]
    endpoint_b = selected_endpoints[1]

    print()
    print("OPEN ENDPOINTS")
    print("--------------")

    print(
        f"Endpoint A : {endpoint_a}"
    )

    print(
        f"Endpoint B : {endpoint_b}"
    )

    # --------------------------------------------------------
    # FIND CLOSING EDGE
    # --------------------------------------------------------

    closing_candidates = find_closing_edges(
        shape,
        endpoint_a,
        endpoint_b,
        set(selected),
    )

    print()
    print("DYNAMIC CLOSING EDGE SEARCH")
    print("----------------------------")

    print(
        f"Closing edges found : "
        f"{len(closing_candidates)}"
    )

    for edge_id, edge in closing_candidates:

        print()
        print(
            f"EDGE {edge_id}"
        )

        print(
            f"  Length : "
            f"{edge_length(edge):.6f}"
        )

        print(
            f"  Vertices : "
            f"{edge_vertex_keys(edge)}"
        )

    # --------------------------------------------------------
    # NO CLOSING EDGE
    # --------------------------------------------------------

    if not closing_candidates:

        print()
        print("STATUS")
        print("------")
        print(
            "OPEN PARTING COMPONENT"
        )

        print(
            "No direct model edge connects "
            "the two endpoints."
        )

        return

    # --------------------------------------------------------
    # CHOOSE BEST CLOSING EDGE
    # --------------------------------------------------------

    closing_candidates.sort(
        key=lambda item:
        edge_length(item[1])
    )

    closing_edge_id, closing_edge = (
        closing_candidates[0]
    )

    completed = list(selected)

    completed.append(
        closing_edge_id
    )

    # --------------------------------------------------------
    # FINAL EDGE SET
    # --------------------------------------------------------

    print()
    print("LOOP COMPLETION")
    print("---------------")

    print(
        f"Original edges : "
        f"{len(selected)}"
    )

    print(
        f"Closing edge   : "
        f"{closing_edge_id}"
    )

    print(
        f"Completed edges: "
        f"{len(completed)}"
    )

    print()
    print(
        f"Completed IDs  : "
        f"{sorted(completed)}"
    )

    # --------------------------------------------------------
    # ORDER
    # --------------------------------------------------------

    completed_edge_vertices = dict(
        edge_vertices
    )

    completed_edge_vertices[
        closing_edge_id
    ] = edge_vertex_keys(
        closing_edge
    )

    ordered = order_component_edges(
        completed,
        completed_edge_vertices,
    )

    print()
    print("WIRE CONSTRUCTION")
    print("-----------------")

    print(
        f"Ordered edges : "
        f"{len(ordered)}"
    )

    wire = build_wire(
        ordered,
        edge_map | {
            closing_edge_id:
            closing_edge
        },
    )

    if wire is None:

        print(
            "Wire construction : FAILED"
        )

        return

    print(
        "Wire construction : SUCCESS"
    )

    print(
        f"Wire closed       : "
        f"{wire.Closed()}"
    )

    # --------------------------------------------------------
    # FINAL RESULT
    # --------------------------------------------------------

    print()
    print("FINAL RESULT")
    print("------------")

    if wire.Closed():

        print(
            "STATUS : CLOSED DYNAMIC "
            "PARTING LOOP"
        )

        print(
            f"Missing edge automatically found : "
            f"{closing_edge_id}"
        )

        print(
            f"Final edge count : "
            f"{len(ordered)}"
        )

        print(
            f"Final edge IDs   : "
            f"{ordered}"
        )

    else:

        print(
            "STATUS : WIRE CREATED "
            "BUT NOT CLOSED"
        )


if __name__ == "__main__":
    main()