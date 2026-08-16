import sys
from pathlib import Path
from math import sqrt

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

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
from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
from OCC.Core.GeomAbs import GeomAbs_Plane
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepGProp import brepgprop

from geometry.topology import build_face_edge_adjacency
from geometry.normal_sampler import sample_face_normals

from analysis.parting_edges import (
    classify_face_normals,
    find_candidate_parting_edges,
)


STEP_FILE = PROJECT_ROOT / "data" / "Part3.stp"

MOLD_DIRECTION = [0.0, 0.0, 1.0]

AREA_TOLERANCE = 1e-4
POINT_TOLERANCE = 1e-6


# =========================================================
# BASIC GEOMETRY
# =========================================================

def vertex_point(vertex):

    p = BRep_Tool.Pnt(vertex)

    return (
        p.X(),
        p.Y(),
        p.Z(),
    )


def edge_vertices(edge):

    result = []

    explorer = TopExp_Explorer(
        edge,
        TopAbs_VERTEX,
    )

    while explorer.More():

        vertex = topods.Vertex(
            explorer.Current()
        )

        if not any(
            vertex.IsSame(existing)
            for existing in result
        ):
            result.append(vertex)

        explorer.Next()

    return result


def edge_length(edge):

    props = GProp_GProps()

    brepgprop.LinearProperties(
        edge,
        props,
    )

    return props.Mass()


def distance_xy(p1, p2):

    return sqrt(
        (p1[0] - p2[0]) ** 2
        + (p1[1] - p2[1]) ** 2
    )


# =========================================================
# LOAD MODEL
# =========================================================

def load_shape():

    reader = STEPControl_Reader()

    if reader.ReadFile(
        str(STEP_FILE)
    ) != IFSelect_RetDone:

        raise RuntimeError(
            "Unable to read STEP file."
        )

    reader.TransferRoots()

    return reader.OneShape()


# =========================================================
# FACE INFORMATION
# =========================================================

def face_area(face):

    props = GProp_GProps()

    brepgprop.SurfaceProperties(
        face,
        props,
    )

    return props.Mass()


def face_center(face):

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


# =========================================================
# CLASSIFICATION
# =========================================================

def classify_faces(shape):

    classifications = {}
    faces = {}

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    face_id = 0

    while explorer.More():

        face = topods.Face(
            explorer.Current()
        )

        face_id += 1

        normals = sample_face_normals(
            face,
            3,
            3,
        )

        classifications[face_id] = (
            classify_face_normals(
                normals,
                MOLD_DIRECTION,
            )
        )

        faces[face_id] = face

        explorer.Next()

    return classifications, faces


# =========================================================
# FIND OPPOSING PLANAR PAIR
# =========================================================

def find_opposing_pair(
    faces,
    classifications,
):

    candidates = []

    for face_id, face in faces.items():

        if classifications.get(face_id) != 1:
            continue

        adaptor = BRepAdaptor_Surface(face)

        if adaptor.GetType() != GeomAbs_Plane:
            continue

        plane = adaptor.Plane()

        normal = plane.Axis().Direction()

        candidates.append(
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

    best = None

    for i in range(len(candidates)):

        id_a, face_a, area_a, normal_a = (
            candidates[i]
        )

        for j in range(i + 1, len(candidates)):

            id_b, face_b, area_b, normal_b = (
                candidates[j]
            )

            if abs(area_a - area_b) > AREA_TOLERANCE:
                continue

            dot = (
                normal_a[0] * normal_b[0]
                + normal_a[1] * normal_b[1]
                + normal_a[2] * normal_b[2]
            )

            if dot > -0.999:
                continue

            center_a = face_center(face_a)
            center_b = face_center(face_b)

            distance = distance_xy(
                center_a,
                center_b,
            )

            candidate = (
                distance,
                id_a,
                face_a,
                id_b,
                face_b,
                area_a,
                area_b,
            )

            if best is None:
                best = candidate

            elif distance > best[0]:
                best = candidate

    return best


# =========================================================
# EDGE ENDPOINT KEY
# =========================================================

def point_key(point):

    return tuple(
        round(value, 6)
        for value in point
    )


def edge_key(edge):

    vertices = edge_vertices(edge)

    if len(vertices) != 2:
        return None

    p0 = point_key(
        vertex_point(vertices[0])
    )

    p1 = point_key(
        vertex_point(vertices[1])
    )

    return tuple(
        sorted(
            [p0, p1]
        )
    )


# =========================================================
# UNIQUE EDGES
# =========================================================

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


# =========================================================
# FIND MODEL EDGE BETWEEN TWO POINTS
# =========================================================

def find_connecting_edge(
    all_edges,
    point_a,
    point_b,
):

    target_a = point_key(point_a)
    target_b = point_key(point_b)

    for edge in all_edges:

        vertices = edge_vertices(edge)

        if len(vertices) != 2:
            continue

        p0 = point_key(
            vertex_point(vertices[0])
        )

        p1 = point_key(
            vertex_point(vertices[1])
        )

        if (
            {p0, p1}
            == {target_a, target_b}
        ):
            return edge

    return None


# =========================================================
# EDGE ENDPOINTS
# =========================================================

def edge_points(edge):

    vertices = edge_vertices(edge)

    return [
        vertex_point(vertex)
        for vertex in vertices
    ]


# =========================================================
# BUILD CONNECTIVITY
# =========================================================

def build_vertex_edge_graph(edges):

    graph = {}

    for index, edge in enumerate(edges):

        points = edge_points(edge)

        if len(points) != 2:
            continue

        a = point_key(points[0])
        b = point_key(points[1])

        graph.setdefault(a, []).append(index)
        graph.setdefault(b, []).append(index)

    return graph


# =========================================================
# ORDER A LOOP
# =========================================================

def order_loop(edges):

    if not edges:
        return []

    graph = build_vertex_edge_graph(
        edges
    )

    if any(
        len(incident) != 2
        for incident in graph.values()
    ):
        return []

    ordered = []

    used = set()

    current_edge_index = 0

    first_points = edge_points(
        edges[0]
    )

    start_vertex = point_key(
        first_points[0]
    )

    current_vertex = start_vertex

    while len(ordered) < len(edges):

        if current_edge_index in used:
            return []

        used.add(
            current_edge_index
        )

        edge = edges[
            current_edge_index
        ]

        ordered.append(edge)

        points = edge_points(edge)

        p0 = point_key(points[0])
        p1 = point_key(points[1])

        if current_vertex == p0:
            next_vertex = p1
        elif current_vertex == p1:
            next_vertex = p0
        else:
            return []

        current_vertex = next_vertex

        if current_vertex == start_vertex:

            if len(ordered) == len(edges):
                return ordered

            return []

        candidates = graph[
            current_vertex
        ]

        unused = [
            index
            for index in candidates
            if index not in used
        ]

        if len(unused) != 1:
            return []

        current_edge_index = unused[0]

    return []


# =========================================================
# FIND TWO SEPARATE LOOPS
# =========================================================

def split_components(edges):

    remaining = list(edges)

    components = []

    while remaining:

        seed = remaining.pop(0)

        component = [seed]

        changed = True

        while changed:

            changed = False

            current_vertices = set()

            for edge in component:

                for point in edge_points(edge):

                    current_vertices.add(
                        point_key(point)
                    )

            for edge in list(remaining):

                edge_vertices_keys = {
                    point_key(point)
                    for point in edge_points(edge)
                }

                if (
                    current_vertices
                    & edge_vertices_keys
                ):

                    component.append(edge)
                    remaining.remove(edge)
                    changed = True

        components.append(
            component
        )

    return components


# =========================================================
# MAIN
# =========================================================

def main():

    print()
    print(
        "DYNAMIC PARTING LOOP V5"
    )
    print(
        "-----------------------"
    )

    shape = load_shape()

    classifications, faces = classify_faces(
        shape
    )

    # -----------------------------------------------------
    # PARTING EDGES
    # -----------------------------------------------------

    face_edges, edge_faces = (
        build_face_edge_adjacency(shape)
    )

    candidate_edges = (
        find_candidate_parting_edges(
            face_edges,
            edge_faces,
            classifications,
        )
    )

    print()
    print(
        "DIRECT PARTING EDGES"
    )
    print(
        "--------------------"
    )

    print(
        f"Count : {len(candidate_edges)}"
    )

    print(
        f"IDs   : {candidate_edges}"
    )

    # -----------------------------------------------------
    # OPPOSING PAIR
    # -----------------------------------------------------

    pair = find_opposing_pair(
        faces,
        classifications,
    )

    if pair is None:

        print(
            "FAILED : no opposing planar pair"
        )

        return

    (
        distance,
        face_a_id,
        face_a,
        face_b_id,
        face_b,
        area_a,
        area_b,
    ) = pair

    print()
    print(
        "SELECTED OPPOSING PLANAR PAIR"
    )
    print(
        "-----------------------------"
    )

    print(
        f"Face A : {face_a_id}"
    )

    print(
        f"Face B : {face_b_id}"
    )

    print(
        f"Area A : {area_a:.6f}"
    )

    print(
        f"Area B : {area_b:.6f}"
    )

    print(
        f"XY distance : {distance:.6f}"
    )

    # -----------------------------------------------------
    # BOUNDARIES
    # -----------------------------------------------------

    edges_a = get_face_edges(
        face_a
    )

    edges_b = get_face_edges(
        face_b
    )

    print()
    print(
        "FACE BOUNDARIES"
    )
    print(
        "---------------"
    )

    print(
        f"Face {face_a_id}: "
        f"{len(edges_a)} edges"
    )

    print(
        f"Face {face_b_id}: "
        f"{len(edges_b)} edges"
    )

    # -----------------------------------------------------
    # EACH FACE SHOULD FORM ITS OWN LOOP
    # -----------------------------------------------------

    loop_a = order_loop(
        edges_a
    )

    loop_b = order_loop(
        edges_b
    )

    print()
    print(
        "FACE LOOP ANALYSIS"
    )
    print(
        "------------------"
    )

    print(
        f"Face A loop : "
        f"{len(loop_a)} edges"
    )

    print(
        f"Face B loop : "
        f"{len(loop_b)} edges"
    )

    # -----------------------------------------------------
    # FIND THE EDGE TO REMOVE FROM FACE B
    #
    # The two opposing faces form two separate
    # loops. We need to open one loop at the edge
    # whose endpoints can be connected to the
    # corresponding endpoint on the other face.
    # -----------------------------------------------------

    print()
    print(
        "SEARCHING LOOP BRIDGE"
    )
    print(
        "---------------------"
    )

    all_model_edges = []

    explorer = TopExp_Explorer(
        shape,
        TopAbs_EDGE,
    )

    while explorer.More():

        all_model_edges.append(
            topods.Edge(
                explorer.Current()
            )
        )

        explorer.Next()

    best_solution = None

    for remove_index, edge_b in enumerate(
        edges_b
    ):

        remaining_b = [
            edge
            for index, edge in enumerate(edges_b)
            if index != remove_index
        ]

        # Removing one edge creates two endpoints.
        removed_points = edge_points(
            edge_b
        )

        if len(removed_points) != 2:
            continue

        p0 = removed_points[0]
        p1 = removed_points[1]

        # Search Face A edges for an edge with
        # corresponding geometry.
        for edge_a in edges_a:

            points_a = edge_points(
                edge_a
            )

            if len(points_a) != 2:
                continue

            # Candidate connector endpoints are
            # cross-paired endpoints.
            candidates = [
                (
                    points_a[0],
                    points_a[1],
                    p0,
                    p1,
                ),
                (
                    points_a[0],
                    points_a[1],
                    p1,
                    p0,
                ),
            ]

            for (
                a0,
                a1,
                b0,
                b1,
            ) in candidates:

                connector = (
                    find_connecting_edge(
                        all_model_edges,
                        a0,
                        b0,
                    )
                )

                if connector is None:
                    continue

                connector2 = (
                    find_connecting_edge(
                        all_model_edges,
                        a1,
                        b1,
                    )
                )

                if connector2 is None:
                    continue

                # We found a geometric bridge.
                solution = (
                    edge_a,
                    edge_b,
                    connector,
                    connector2,
                )

                best_solution = solution

                break

            if best_solution:
                break

        if best_solution:
            break

    # -----------------------------------------------------
    # IF BRIDGE NOT FOUND
    # -----------------------------------------------------

    if best_solution is None:

        print(
            "No geometric bridge found."
        )

        print()
        print(
            "STATUS : "
            "BRIDGE DISCOVERY FAILED"
        )

        return

    edge_a,
    edge_b,
    connector,
    connector2 = best_solution

    print()
    print(
        "BRIDGE CANDIDATE FOUND"
    )
    print(
        "----------------------"
    )

    print(
        "Face A edge : "
        f"{edge_length(edge_a):.6f}"
    )

    print(
        "Face B edge : "
        f"{edge_length(edge_b):.6f}"
    )

    print(
        "Connector 1 length : "
        f"{edge_length(connector):.6f}"
    )

    print(
        "Connector 2 length : "
        f"{edge_length(connector2):.6f}"
    )

    # -----------------------------------------------------
    # BUILD CANDIDATE EDGE SET
    # -----------------------------------------------------

    candidate = unique_edges(
        [
            edge
            for edge in edges_a
            if not edge.IsSame(edge_a)
        ]
        + [
            edge
            for edge in edges_b
            if not edge.IsSame(edge_b)
        ]
        + [
            connector,
            connector2,
        ]
    )

    print()
    print(
        "COMPLETED DYNAMIC BOUNDARY"
    )
    print(
        "--------------------------"
    )

    print(
        f"Edges : {len(candidate)}"
    )

    # -----------------------------------------------------
    # TRY ORDERING
    # -----------------------------------------------------

    ordered = order_loop(
        candidate
    )

    print()
    print(
        "ORDERED LOOP"
    )
    print(
        "------------"
    )

    print(
        f"Edges : {len(ordered)}"
    )

    # -----------------------------------------------------
    # WIRE
    # -----------------------------------------------------

    if not ordered:

        print()
        print(
            "WIRE VALIDATION"
        )
        print(
            "---------------"
        )

        print(
            "Wire construction : FAILED"
        )

        print()
        print(
            "STATUS : "
            "DYNAMIC LOOP NOT YET CLOSED"
        )

        return

    builder = (
        BRepBuilderAPI_MakeWire()
    )

    for edge in ordered:
        builder.Add(edge)

    print()
    print(
        "WIRE VALIDATION"
    )
    print(
        "---------------"
    )

    if not builder.IsDone():

        print(
            "Wire construction : FAILED"
        )

        return

    wire = builder.Wire()

    print(
        "Wire construction : SUCCESS"
    )

    print(
        f"Wire closed : "
        f"{wire.Closed()}"
    )

    print()
    print(
        "FINAL RESULT"
    )
    print(
        "------------"
    )

    if wire.Closed():

        print(
            "STATUS : "
            "CLOSED DYNAMIC PARTING LOOP"
        )

    else:

        print(
            "STATUS : "
            "WIRE NOT CLOSED"
        )


if __name__ == "__main__":
    main()