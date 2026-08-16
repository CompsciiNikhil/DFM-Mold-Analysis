import sys
from pathlib import Path
from math import sqrt

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE, TopAbs_EDGE, TopAbs_VERTEX
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopoDS import topods
from OCC.Core.BRep import BRep_Tool
from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeWire
from OCC.Core.TopTools import TopTools_IndexedMapOfShape
from OCC.Core.TopExp import topexp

from geometry.topology import build_face_edge_adjacency
from geometry.normal_sampler import sample_face_normals

from analysis.parting_edges import (
    classify_face_normals,
    find_candidate_parting_edges,
)


STEP_FILE = PROJECT_ROOT / "data" / "Part3.stp"

MOLD_DIRECTION = [0.0, 0.0, 1.0]

NORMAL_TOLERANCE = 0.05
AREA_TOLERANCE = 1e-4
POINT_TOLERANCE = 1e-6


# ---------------------------------------------------------
# BASIC GEOMETRY
# ---------------------------------------------------------

def vertex_point(vertex):
    """
    Return XYZ coordinates of a TopoDS_Vertex.
    """
    pnt = BRep_Tool.Pnt(vertex)

    return (
        pnt.X(),
        pnt.Y(),
        pnt.Z(),
    )


def edge_vertices(edge):
    """
    Return the two endpoint vertices of an edge.
    """
    vertices = []

    explorer = TopExp_Explorer(
        edge,
        TopAbs_VERTEX,
    )

    while explorer.More():
        vertex = topods.Vertex(explorer.Current())

        if not any(
            vertex.IsSame(existing)
            for existing in vertices
        ):
            vertices.append(vertex)

        explorer.Next()

    return vertices


def point_distance(a, b):
    return sqrt(
        (a[0] - b[0]) ** 2
        + (a[1] - b[1]) ** 2
        + (a[2] - b[2]) ** 2
    )


def edge_key(edge):
    """
    Geometry/topology-independent endpoint key.
    """
    vertices = edge_vertices(edge)

    if len(vertices) != 2:
        return None

    points = [
        vertex_point(v)
        for v in vertices
    ]

    return tuple(
        sorted(
            (
                tuple(round(x, 7) for x in points[0]),
                tuple(round(x, 7) for x in points[1]),
            )
        )
    )


# ---------------------------------------------------------
# LOAD STEP
# ---------------------------------------------------------

def load_shape():
    reader = STEPControl_Reader()

    status = reader.ReadFile(str(STEP_FILE))

    if status != IFSelect_RetDone:
        raise RuntimeError(
            f"Could not read STEP file: {STEP_FILE}"
        )

    reader.TransferRoots()

    return reader.OneShape()


# ---------------------------------------------------------
# FACE CLASSIFICATION
# ---------------------------------------------------------

def classify_faces(shape):
    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    classifications = {}

    face_objects = {}

    face_id = 0

    while explorer.More():

        face = topods.Face(explorer.Current())

        face_id += 1

        normals = sample_face_normals(
            face,
            3,
            3,
        )

        classification = classify_face_normals(
            normals,
            MOLD_DIRECTION,
        )

        classifications[face_id] = classification
        face_objects[face_id] = face

        explorer.Next()

    return classifications, face_objects


# ---------------------------------------------------------
# FACE AREA
# ---------------------------------------------------------

def face_area(face):
    from OCC.Core.GProp import GProp_GProps
    from OCC.Core.BRepGProp import brepgprop

    props = GProp_GProps()

    brepgprop.SurfaceProperties(
        face,
        props,
    )

    return props.Mass()


# ---------------------------------------------------------
# FACE CENTER
# ---------------------------------------------------------

def face_center(face):
    from OCC.Core.GProp import GProp_GProps
    from OCC.Core.BRepGProp import brepgprop

    props = GProp_GProps()

    brepgprop.SurfaceProperties(
        face,
        props,
    )

    p = props.CentreOfMass()

    return (
        p.X(),
        p.Y(),
        p.Z(),
    )


# ---------------------------------------------------------
# FIND POSITIVE PLANAR OPPOSING PAIR
# ---------------------------------------------------------

def find_opposing_pair(
    face_objects,
    classifications,
):
    planar_faces = []

    from OCC.Core.GeomAbs import GeomAbs_Plane
    from OCC.Core.BRepAdaptor import BRepAdaptor_Surface

    for face_id, face in face_objects.items():

        if classifications.get(face_id) != 1:
            continue

        adaptor = BRepAdaptor_Surface(face)

        if adaptor.GetType() != GeomAbs_Plane:
            continue

        surface = adaptor.Plane()

        normal = surface.Axis().Direction()

        planar_faces.append(
            (
                face_id,
                face,
                face_area(face),
                (
                    normal.X(),
                    normal.Y(),
                    normal.Z(),
                ),
            )
        )

    best_pair = None

    for i in range(len(planar_faces)):

        id_a, face_a, area_a, normal_a = planar_faces[i]

        for j in range(i + 1, len(planar_faces)):

            id_b, face_b, area_b, normal_b = planar_faces[j]

            area_error = abs(area_a - area_b)

            if area_error > AREA_TOLERANCE:
                continue

            dot = (
                normal_a[0] * normal_b[0]
                + normal_a[1] * normal_b[1]
                + normal_a[2] * normal_b[2]
            )

            # Opposing normals
            if dot > -0.999:
                continue

            center_a = face_center(face_a)
            center_b = face_center(face_b)

            xy_distance = sqrt(
                (center_a[0] - center_b[0]) ** 2
                + (center_a[1] - center_b[1]) ** 2
            )

            candidate = (
                xy_distance,
                id_a,
                face_a,
                id_b,
                face_b,
                area_a,
                area_b,
            )

            if best_pair is None or candidate[0] > best_pair[0]:
                best_pair = candidate

    return best_pair


# ---------------------------------------------------------
# FACE BOUNDARY EDGES
# ---------------------------------------------------------

def get_face_edges(face):

    edges = []

    explorer = TopExp_Explorer(
        face,
        TopAbs_EDGE,
    )

    while explorer.More():

        edge = topods.Edge(
            explorer.Current()
        )

        if not any(
            edge.IsSame(existing)
            for existing in edges
        ):
            edges.append(edge)

        explorer.Next()

    return edges


# ---------------------------------------------------------
# COMBINE TWO FACE BOUNDARIES
# ---------------------------------------------------------

def unique_edges(edges):

    result = []

    seen = set()

    for edge in edges:

        key = edge_key(edge)

        if key is None:
            continue

        if key in seen:
            continue

        seen.add(key)
        result.append(edge)

    return result


# ---------------------------------------------------------
# BUILD VERTEX -> EDGES GRAPH
# ---------------------------------------------------------

def build_graph(edges):

    graph = {}

    edge_info = []

    for index, edge in enumerate(edges):

        vertices = edge_vertices(edge)

        if len(vertices) != 2:
            continue

        p0 = vertex_point(vertices[0])
        p1 = vertex_point(vertices[1])

        k0 = tuple(
            round(v, 7)
            for v in p0
        )

        k1 = tuple(
            round(v, 7)
            for v in p1
        )

        graph.setdefault(k0, []).append(index)
        graph.setdefault(k1, []).append(index)

        edge_info.append(
            (
                index,
                edge,
                k0,
                k1,
            )
        )

    return graph, edge_info


# ---------------------------------------------------------
# FIND CONTINUOUS LOOP
# ---------------------------------------------------------

def order_closed_loop(edges):

    if not edges:
        return []

    graph, edge_info = build_graph(edges)

    if not edge_info:
        return []

    # A valid closed loop must have degree 2
    # at every vertex.
    invalid_vertices = [
        vertex
        for vertex, incident in graph.items()
        if len(incident) != 2
    ]

    if invalid_vertices:
        print()
        print("INVALID LOOP GRAPH")
        print("------------------")

        for vertex in invalid_vertices:
            print(
                f"Vertex {vertex} has "
                f"{len(graph[vertex])} incident edges"
            )

        return []

    # Start from the first edge.
    first_index, first_edge, start_v0, start_v1 = edge_info[0]

    ordered = []
    used = set()

    current_edge_index = first_index
    current_vertex = start_v0
    start_vertex = start_v0

    while True:

        if current_edge_index in used:
            break

        # Find the actual edge record.
        record = next(
            item
            for item in edge_info
            if item[0] == current_edge_index
        )

        _, edge, v0, v1 = record

        ordered.append(edge)
        used.add(current_edge_index)

        # Move through this edge to its opposite vertex.
        if current_vertex == v0:
            next_vertex = v1
        elif current_vertex == v1:
            next_vertex = v0
        else:
            return []

        current_vertex = next_vertex

        # We have returned to the starting vertex.
        if current_vertex == start_vertex:

            # A valid loop must have consumed
            # every edge.
            if len(used) == len(edge_info):
                return ordered

            # Returned early -> disconnected
            # or multiple cycles.
            return []

        # Find an unused edge connected to current_vertex.
        candidates = graph.get(
            current_vertex,
            [],
        )

        next_edges = [
            index
            for index in candidates
            if index not in used
        ]

        if not next_edges:
            return []

        # For a degree-2 graph there should be
        # exactly one unused edge here.
        current_edge_index = next_edges[0]

    return []


# ---------------------------------------------------------
# WIRE
# ---------------------------------------------------------

def build_wire(ordered_edges):

    builder = BRepBuilderAPI_MakeWire()

    for edge in ordered_edges:
        builder.Add(edge)

    if not builder.IsDone():
        return None

    return builder.Wire()


# ---------------------------------------------------------
# MAIN
# ---------------------------------------------------------

def main():

    print()
    print("DYNAMIC PARTING LOOP V4")
    print("-----------------------")

    shape = load_shape()

    # Count model faces
    face_explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    face_count = 0

    while face_explorer.More():
        face_count += 1
        face_explorer.Next()

    print(f"Faces : {face_count}")

    # -----------------------------------------------------
    # CLASSIFICATION
    # -----------------------------------------------------

    classifications, face_objects = classify_faces(
        shape
    )

    print()
    print("FACE CLASSIFICATION")
    print("-------------------")

    positive = sum(
        1
        for value in classifications.values()
        if value == 1
    )

    neutral = sum(
        1
        for value in classifications.values()
        if value == 0
    )

    negative = sum(
        1
        for value in classifications.values()
        if value == -1
    )

    print(f"+1 : {positive}")
    print(f" 0 : {neutral}")
    print(f"-1 : {negative}")

    # -----------------------------------------------------
    # DIRECT PARTING EDGES
    # -----------------------------------------------------

    face_edges, edge_faces = build_face_edge_adjacency(
        shape
    )

    candidate_edges = find_candidate_parting_edges(
        face_edges,
        edge_faces,
        classifications,
    )

    print()
    print("DIRECT PARTING EDGES")
    print("--------------------")
    print(f"Count : {len(candidate_edges)}")
    print(f"IDs   : {candidate_edges}")

    # -----------------------------------------------------
    # SEED FACES
    # -----------------------------------------------------

    seed_faces = set()

    for edge_id in candidate_edges:

        for face_id in edge_faces.get(
            edge_id,
            [],
        ):

            if classifications.get(face_id) == 1:
                seed_faces.add(face_id)

    print()
    print("SEED FACES")
    print("----------")
    print(
        f"Faces : {sorted(seed_faces)}"
    )

    # -----------------------------------------------------
    # FIND OPPOSING PAIR
    # -----------------------------------------------------

    pair = find_opposing_pair(
        face_objects,
        classifications,
    )

    if pair is None:

        print()
        print("STATUS")
        print("------")
        print(
            "FAILED : no opposing planar pair found"
        )

        return

    (
        xy_distance,
        face_a_id,
        face_a,
        face_b_id,
        face_b,
        area_a,
        area_b,
    ) = pair

    print()
    print("SELECTED OPPOSING PLANAR PAIR")
    print("-----------------------------")

    print(f"Face A : {face_a_id}")
    print(f"Face B : {face_b_id}")
    print(f"Area A : {area_a:.6f}")
    print(f"Area B : {area_b:.6f}")
    print(
        f"XY distance : {xy_distance:.6f}"
    )

    # -----------------------------------------------------
    # FACE BOUNDARIES
    # -----------------------------------------------------

    edges_a = get_face_edges(face_a)
    edges_b = get_face_edges(face_b)

    print()
    print("FACE BOUNDARIES")
    print("---------------")

    print(
        f"Face {face_a_id}: "
        f"{len(edges_a)} edges"
    )

    print(
        f"Face {face_b_id}: "
        f"{len(edges_b)} edges"
    )

    # -----------------------------------------------------
    # UNIQUE COMBINED BOUNDARY
    # -----------------------------------------------------

    combined = unique_edges(
        edges_a + edges_b
    )

    print()
    print("COMBINED BOUNDARY")
    print("-----------------")
    print(
        f"Unique edges : {len(combined)}"
    )

    # -----------------------------------------------------
    # GRAPH ANALYSIS
    # -----------------------------------------------------

    graph, edge_info = build_graph(
        combined
    )

    print()
    print("VERTEX DEGREE ANALYSIS")
    print("----------------------")

    for vertex, incident in graph.items():

        if len(incident) != 2:

            print(
                f"Vertex {vertex} "
                f"degree={len(incident)}"
            )

    all_degree_two = all(
        len(edges) == 2
        for edges in graph.values()
    )

    print()
    print(
        f"All vertices degree 2 : "
        f"{all_degree_two}"
    )

    # -----------------------------------------------------
    # ORDER LOOP
    # -----------------------------------------------------

    ordered_edges = order_closed_loop(
        combined
    )

    print()
    print("ORDERED DYNAMIC LOOP")
    print("--------------------")

    print(
        f"Ordered edges : "
        f"{len(ordered_edges)}"
    )

    if ordered_edges:

        for i, edge in enumerate(
            ordered_edges,
            start=1,
        ):

            vertices = edge_vertices(
                edge
            )

            points = [
                vertex_point(v)
                for v in vertices
            ]

            print(
                f"{i:2d}. "
                f"{points[0]} -> "
                f"{points[1]}"
            )

    # -----------------------------------------------------
    # WIRE
    # -----------------------------------------------------

    wire = None

    if ordered_edges:

        wire = build_wire(
            ordered_edges
        )

    print()
    print("WIRE VALIDATION")
    print("---------------")

    if wire is None:

        print(
            "Wire construction : FAILED"
        )

    else:

        print(
            "Wire construction : SUCCESS"
        )

        print(
            f"Wire closed : "
            f"{wire.Closed()}"
        )

        print(
            f"Wire null   : "
            f"{wire.IsNull()}"
        )

    # -----------------------------------------------------
    # FINAL
    # -----------------------------------------------------

    print()
    print("FINAL RESULT")
    print("------------")

    if (
        ordered_edges
        and len(ordered_edges) == len(combined)
        and wire is not None
        and wire.Closed()
    ):

        print(
            "STATUS : CLOSED DYNAMIC PARTING LOOP"
        )

        print(
            f"Final edge count : "
            f"{len(ordered_edges)}"
        )

    else:

        print(
            "STATUS : LOOP COMPLETION FAILED"
        )


if __name__ == "__main__":
    main()