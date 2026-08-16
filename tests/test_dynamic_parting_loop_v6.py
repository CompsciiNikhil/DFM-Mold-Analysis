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

def as_edge(shape):
    """
    Force a TopoDS shape into a TopoDS_Edge.
    """
    try:
        return topods.Edge(shape)
    except Exception:
        return None


def vertex_point(vertex):

    vertex = topods.Vertex(vertex)

    p = BRep_Tool.Pnt(vertex)

    return (
        p.X(),
        p.Y(),
        p.Z(),
    )


def edge_vertices(edge):

    edge = as_edge(edge)

    if edge is None:
        return []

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


def edge_points(edge):

    edge = as_edge(edge)

    if edge is None:
        return []

    return [
        vertex_point(vertex)
        for vertex in edge_vertices(edge)
    ]


def edge_length(edge):

    edge = as_edge(edge)

    if edge is None:
        return None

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


def distance_3d(p1, p2):

    return sqrt(
        (p1[0] - p2[0]) ** 2
        + (p1[1] - p2[1]) ** 2
        + (p1[2] - p2[2]) ** 2
    )


def point_key(point):

    return tuple(
        round(value, 6)
        for value in point
    )


def edge_key(edge):

    points = edge_points(edge)

    if len(points) != 2:
        return None

    p0 = point_key(points[0])
    p1 = point_key(points[1])

    return tuple(
        sorted(
            [p0, p1]
        )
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

        edge = as_edge(
            explorer.Current()
        )

        if edge is not None:

            if not any(
                edge.IsSame(existing)
                for existing in edges
            ):
                edges.append(edge)

        explorer.Next()

    return edges


# =========================================================
# FACE CLASSIFICATION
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

        face = explorer.Current()

        face = topods.Face(face)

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

        (
            id_a,
            face_a,
            area_a,
            normal_a,
        ) = candidates[i]

        for j in range(i + 1, len(candidates)):

            (
                id_b,
                face_b,
                area_b,
                normal_b,
            ) = candidates[j]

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
# MODEL EDGES
# =========================================================

def get_all_model_edges(shape):

    edges = []

    explorer = TopExp_Explorer(
        shape,
        TopAbs_EDGE,
    )

    while explorer.More():

        edge = as_edge(
            explorer.Current()
        )

        if edge is not None:

            if not any(
                edge.IsSame(existing)
                for existing in edges
            ):
                edges.append(edge)

        explorer.Next()

    return edges


# =========================================================
# FIND EDGE BETWEEN TWO EXACT ENDPOINTS
# =========================================================

def find_connecting_edges(
    all_edges,
    point_a,
    point_b,
):

    target_a = point_key(point_a)
    target_b = point_key(point_b)

    matches = []

    for edge in all_edges:

        edge = as_edge(edge)

        if edge is None:
            continue

        points = edge_points(edge)

        if len(points) != 2:
            continue

        p0 = point_key(points[0])
        p1 = point_key(points[1])

        if {p0, p1} == {target_a, target_b}:

            matches.append(edge)

    return matches


# =========================================================
# UNIQUE EDGES
# =========================================================

def unique_edges(edges):

    result = []

    seen = set()

    for edge in edges:

        edge = as_edge(edge)

        if edge is None:
            continue

        key = edge_key(edge)

        if key is None:
            continue

        if key in seen:
            continue

        seen.add(key)

        result.append(edge)

    return result


# =========================================================
# BUILD VERTEX GRAPH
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
# ORDER CLOSED LOOP
# =========================================================

def order_loop(edges):

    edges = unique_edges(edges)

    if not edges:
        return []

    graph = build_vertex_edge_graph(
        edges
    )

    # Every vertex in a closed loop must have degree 2.
    if any(
        len(incident) != 2
        for incident in graph.values()
    ):
        return []

    ordered = []

    used = set()

    first_edge = edges[0]

    first_points = edge_points(
        first_edge
    )

    if len(first_points) != 2:
        return []

    start_vertex = point_key(
        first_points[0]
    )

    current_vertex = start_vertex

    current_edge_index = 0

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

        if len(points) != 2:
            return []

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

        candidates = graph.get(
            current_vertex,
            [],
        )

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
# PRINT EDGE
# =========================================================

def print_edge_details(
    label,
    edge,
):

    edge = as_edge(edge)

    print()
    print(label)
    print("-" * len(label))

    if edge is None:

        print("INVALID EDGE")

        return

    points = edge_points(edge)

    print(
        f"Type   : {type(edge)}"
    )

    length = edge_length(edge)

    if length is not None:

        print(
            f"Length : {length:.6f}"
        )

    for i, point in enumerate(points):

        print(
            f"P{i} : "
            f"({point[0]:.6f}, "
            f"{point[1]:.6f}, "
            f"{point[2]:.6f})"
        )


# =========================================================
# MAIN
# =========================================================

def main():

    print()
    print(
        "DYNAMIC PARTING LOOP V6"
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

        print()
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
    # FACE BOUNDARIES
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
    # MODEL EDGES
    # -----------------------------------------------------

    all_model_edges = get_all_model_edges(
        shape
    )

    print()
    print(
        "MODEL EDGE INVENTORY"
    )
    print(
        "--------------------"
    )

    print(
        f"Unique model edges : "
        f"{len(all_model_edges)}"
    )

    # -----------------------------------------------------
    # SEARCH ALL BRIDGE CANDIDATES
    # -----------------------------------------------------

    print()
    print(
        "SEARCHING LOOP BRIDGES"
    )
    print(
        "---------------------"
    )

    bridge_candidates = []

    for edge_a_index, edge_a in enumerate(
        edges_a
    ):

        points_a = edge_points(
            edge_a
        )

        if len(points_a) != 2:
            continue

        for edge_b_index, edge_b in enumerate(
            edges_b
        ):

            points_b = edge_points(
                edge_b
            )

            if len(points_b) != 2:
                continue

            # Cross pairing 1
            connector1_matches = (
                find_connecting_edges(
                    all_model_edges,
                    points_a[0],
                    points_b[0],
                )
            )

            connector2_matches = (
                find_connecting_edges(
                    all_model_edges,
                    points_a[1],
                    points_b[1],
                )
            )

            for connector1 in connector1_matches:

                for connector2 in connector2_matches:

                    connector1 = as_edge(
                        connector1
                    )

                    connector2 = as_edge(
                        connector2
                    )

                    if (
                        connector1 is None
                        or connector2 is None
                    ):
                        continue

                    len1 = edge_length(
                        connector1
                    )

                    len2 = edge_length(
                        connector2
                    )

                    if (
                        len1 is None
                        or len2 is None
                    ):
                        continue

                    symmetry_error = abs(
                        len1 - len2
                    )

                    total_connector_length = (
                        len1 + len2
                    )

                    bridge_candidates.append(
                        {
                            "edge_a": edge_a,
                            "edge_b": edge_b,
                            "connector1": connector1,
                            "connector2": connector2,
                            "len1": len1,
                            "len2": len2,
                            "symmetry_error": symmetry_error,
                            "total_length":
                                total_connector_length,
                            "pairing": "same",
                        }
                    )

            # Cross pairing 2
            connector1_matches = (
                find_connecting_edges(
                    all_model_edges,
                    points_a[0],
                    points_b[1],
                )
            )

            connector2_matches = (
                find_connecting_edges(
                    all_model_edges,
                    points_a[1],
                    points_b[0],
                )
            )

            for connector1 in connector1_matches:

                for connector2 in connector2_matches:

                    connector1 = as_edge(
                        connector1
                    )

                    connector2 = as_edge(
                        connector2
                    )

                    if (
                        connector1 is None
                        or connector2 is None
                    ):
                        continue

                    len1 = edge_length(
                        connector1
                    )

                    len2 = edge_length(
                        connector2
                    )

                    if (
                        len1 is None
                        or len2 is None
                    ):
                        continue

                    symmetry_error = abs(
                        len1 - len2
                    )

                    total_connector_length = (
                        len1 + len2
                    )

                    bridge_candidates.append(
                        {
                            "edge_a": edge_a,
                            "edge_b": edge_b,
                            "connector1": connector1,
                            "connector2": connector2,
                            "len1": len1,
                            "len2": len2,
                            "symmetry_error": symmetry_error,
                            "total_length":
                                total_connector_length,
                            "pairing": "cross",
                        }
                    )

    # -----------------------------------------------------
    # REMOVE DUPLICATES
    # -----------------------------------------------------

    unique_bridges = []

    seen = set()

    for candidate in bridge_candidates:

        key = (
            edge_key(candidate["edge_a"]),
            edge_key(candidate["edge_b"]),
            edge_key(candidate["connector1"]),
            edge_key(candidate["connector2"]),
        )

        if key in seen:
            continue

        seen.add(key)

        unique_bridges.append(
            candidate
        )

    # -----------------------------------------------------
    # RANK
    # -----------------------------------------------------

    unique_bridges.sort(
        key=lambda item: (
            item["symmetry_error"],
            item["total_length"],
        )
    )

    print()
    print(
        f"Bridge candidates found : "
        f"{len(unique_bridges)}"
    )

    if not unique_bridges:

        print()
        print(
            "STATUS : "
            "NO GEOMETRIC BRIDGE FOUND"
        )

        return

    # -----------------------------------------------------
    # SHOW TOP CANDIDATES
    # -----------------------------------------------------

    print()
    print(
        "TOP BRIDGE CANDIDATES"
    )
    print(
        "---------------------"
    )

    for index, candidate in enumerate(
        unique_bridges[:10],
        start=1,
    ):

        edge_a = candidate["edge_a"]
        edge_b = candidate["edge_b"]
        connector1 = candidate["connector1"]
        connector2 = candidate["connector2"]

        print()
        print(
            f"Candidate {index}"
        )

        print(
            f"  Face A edge length : "
            f"{edge_length(edge_a):.6f}"
        )

        print(
            f"  Face B edge length : "
            f"{edge_length(edge_b):.6f}"
        )

        print(
            f"  Connector 1        : "
            f"{candidate['len1']:.6f}"
        )

        print(
            f"  Connector 2        : "
            f"{candidate['len2']:.6f}"
        )

        print(
            f"  Symmetry error     : "
            f"{candidate['symmetry_error']:.6f}"
        )

        print(
            f"  Total connector    : "
            f"{candidate['total_length']:.6f}"
        )

        print(
            f"  Pairing            : "
            f"{candidate['pairing']}"
        )

    # -----------------------------------------------------
    # SELECT BEST
    # -----------------------------------------------------

    best = unique_bridges[0]

    edge_a = best["edge_a"]
    edge_b = best["edge_b"]
    connector1 = best["connector1"]
    connector2 = best["connector2"]

    print()
    print(
        "SELECTED BRIDGE"
    )
    print(
        "---------------"
    )

    print(
        f"Face A edge length : "
        f"{edge_length(edge_a):.6f}"
    )

    print(
        f"Face B edge length : "
        f"{edge_length(edge_b):.6f}"
    )

    print(
        f"Connector 1 length : "
        f"{best['len1']:.6f}"
    )

    print(
        f"Connector 2 length : "
        f"{best['len2']:.6f}"
    )

    print(
        f"Symmetry error     : "
        f"{best['symmetry_error']:.6f}"
    )

    # -----------------------------------------------------
    # CONNECTOR DETAILS
    # -----------------------------------------------------

    print_edge_details(
        "CONNECTOR 1",
        connector1,
    )

    print_edge_details(
        "CONNECTOR 2",
        connector2,
    )

    # -----------------------------------------------------
    # BUILD CANDIDATE
    # -----------------------------------------------------

    candidate_edges = unique_edges(
        [
            edge
            for edge in edges_a
            if not edge.IsSame(edge_a)
        ]
        +
        [
            edge
            for edge in edges_b
            if not edge.IsSame(edge_b)
        ]
        +
        [
            connector1,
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
        f"Candidate edges : "
        f"{len(candidate_edges)}"
    )

    # -----------------------------------------------------
    # DEGREE ANALYSIS
    # -----------------------------------------------------

    graph = build_vertex_edge_graph(
        candidate_edges
    )

    print()
    print(
        "VERTEX DEGREE ANALYSIS"
    )
    print(
        "----------------------"
    )

    invalid_vertices = [
        (
            vertex,
            len(incident)
        )
        for vertex, incident
        in graph.items()
        if len(incident) != 2
    ]

    print(
        f"Vertices : {len(graph)}"
    )

    print(
        f"Invalid degree vertices : "
        f"{len(invalid_vertices)}"
    )

    for vertex, degree in invalid_vertices:

        print(
            f"  {vertex} -> degree {degree}"
        )

    # -----------------------------------------------------
    # ORDER LOOP
    # -----------------------------------------------------

    ordered = order_loop(
        candidate_edges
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

    if not ordered:

        print()
        print(
            "STATUS : "
            "DYNAMIC LOOP NOT YET CLOSED"
        )

        return

    # -----------------------------------------------------
    # WIRE
    # -----------------------------------------------------

    builder = (
        BRepBuilderAPI_MakeWire()
    )

    for edge in ordered:

        edge = as_edge(edge)

        if edge is None:

            print(
                "Invalid edge encountered."
            )

            return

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

    # -----------------------------------------------------
    # FINAL
    # -----------------------------------------------------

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