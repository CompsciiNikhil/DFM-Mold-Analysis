import numpy as np
from math import sqrt

from OCC.Core.TopAbs import (
    TopAbs_FACE,
    TopAbs_EDGE,
    TopAbs_VERTEX,
)
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopoDS import topods
from OCC.Core.BRep import BRep_Tool
from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
from OCC.Core.GeomAbs import GeomAbs_Plane
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepGProp import brepgprop
from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeWire


from geometry.normal_sampler import sample_face_normals
from geometry.topology import build_face_edge_adjacency

from analysis.parting_edges import (
    classify_face_normals,
    find_candidate_parting_edges,
)


# =========================================================
# TOLERANCES
# =========================================================

AREA_TOLERANCE = 1e-4
POINT_TOLERANCE = 1e-6


# =========================================================
# NORMAL CLASSIFICATION
# =========================================================

def classify_normal(normal, direction, tolerance=1e-6):
    """
    Classify a surface normal relative to a mold direction.

    Returns:
        1  -> accessible side
        0  -> transition / neutral
        -1 -> opposite / undercut side
    """

    n = np.array([
        normal.X(),
        normal.Y(),
        normal.Z(),
    ], dtype=float)

    d = np.asarray(direction, dtype=float)

    norm = np.linalg.norm(d)

    if norm == 0:
        raise ValueError("Mold direction cannot be zero.")

    d /= norm

    dot = float(np.dot(n, d))

    if dot > tolerance:
        return 1

    if dot < -tolerance:
        return -1

    return 0


# =========================================================
# BASIC SHAPE HELPERS
# =========================================================

def as_edge(shape):
    """
    Convert a TopoDS shape into a TopoDS_Edge.
    """

    try:
        return topods.Edge(shape)
    except Exception:
        return None


def as_vertex(shape):
    """
    Convert a TopoDS shape into a TopoDS_Vertex.
    """

    try:
        return topods.Vertex(shape)
    except Exception:
        return None


def vertex_point(vertex):
    """
    Return XYZ coordinates of a vertex.
    """

    vertex = as_vertex(vertex)

    if vertex is None:
        return None

    point = BRep_Tool.Pnt(vertex)

    return (
        point.X(),
        point.Y(),
        point.Z(),
    )


def edge_vertices(edge):
    """
    Return unique vertices belonging to an edge.
    """

    edge = as_edge(edge)

    if edge is None:
        return []

    vertices = []

    explorer = TopExp_Explorer(
        edge,
        TopAbs_VERTEX,
    )

    while explorer.More():

        vertex = as_vertex(
            explorer.Current()
        )

        if vertex is not None:

            if not any(
                vertex.IsSame(existing)
                for existing in vertices
            ):
                vertices.append(vertex)

        explorer.Next()

    return vertices


def edge_points(edge):
    """
    Return the two endpoint coordinates of an edge.
    """

    vertices = edge_vertices(edge)

    return [
        vertex_point(vertex)
        for vertex in vertices
    ]


def edge_length(edge):
    """
    Return geometric length of an edge.
    """

    edge = as_edge(edge)

    if edge is None:
        return None

    props = GProp_GProps()

    brepgprop.LinearProperties(
        edge,
        props,
    )

    return props.Mass()


def face_area(face):
    """
    Return surface area of a face.
    """

    props = GProp_GProps()

    brepgprop.SurfaceProperties(
        face,
        props,
    )

    return props.Mass()


def face_center(face):
    """
    Return center of mass of a face.
    """

    props = GProp_GProps()

    brepgprop.SurfaceProperties(
        face,
        props,
    )

    point = props.CentreOfMass()

    return (
        point.X(),
        point.Y(),
        point.Z(),
    )


def distance_xy(point_a, point_b):
    """
    XY-plane distance between two points.
    """

    return sqrt(
        (point_a[0] - point_b[0]) ** 2
        +
        (point_a[1] - point_b[1]) ** 2
    )


def distance_3d(point_a, point_b):
    """
    3D distance between two points.
    """

    return sqrt(
        (point_a[0] - point_b[0]) ** 2
        +
        (point_a[1] - point_b[1]) ** 2
        +
        (point_a[2] - point_b[2]) ** 2
    )


# =========================================================
# KEYS
# =========================================================

def point_key(point):
    """
    Stable rounded representation of a point.
    """

    return tuple(
        round(value, 6)
        for value in point
    )


def edge_key(edge):
    """
    Stable key based on the two endpoint coordinates.
    """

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
# FACE INFORMATION
# =========================================================

def get_faces(shape):
    """
    Return:

        face_id -> TopoDS_Face
    """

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

        faces[face_id] = face

        explorer.Next()

    return faces


def classify_faces(
    shape,
    mold_direction,
):
    """
    Classify every face relative to the mold direction.

    Returns:

        classifications
        faces
    """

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

        classification = classify_face_normals(
            normals,
            mold_direction,
        )

        classifications[face_id] = classification
        faces[face_id] = face

        explorer.Next()

    return classifications, faces


# =========================================================
# FACE BOUNDARIES
# =========================================================

def get_face_edges(face):
    """
    Return unique model edges belonging to a face.
    """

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
# OPPOSING PLANAR PAIR
# =========================================================

def find_opposing_planar_pair(
    faces,
    classifications,
):
    """
    Find the best opposing planar face pair.

    Criteria:

    1. Face must be classified as +1.
    2. Both faces must be planar.
    3. Areas must match.
    4. Normals must oppose each other.
    5. Select the pair with greatest XY separation.

    Returns:

        {
            "face_a_id": ...,
            "face_b_id": ...,
            "face_a": ...,
            "face_b": ...,
            "area_a": ...,
            "area_b": ...,
            "distance_xy": ...
        }

    or None.
    """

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
                +
                normal_a[1] * normal_b[1]
                +
                normal_a[2] * normal_b[2]
            )

            if dot > -0.999:
                continue

            center_a = face_center(face_a)
            center_b = face_center(face_b)

            separation = distance_xy(
                center_a,
                center_b,
            )

            candidate = {
                "face_a_id": id_a,
                "face_b_id": id_b,
                "face_a": face_a,
                "face_b": face_b,
                "area_a": area_a,
                "area_b": area_b,
                "distance_xy": separation,
                "normal_a": normal_a,
                "normal_b": normal_b,
            }

            if best is None:
                best = candidate

            elif separation > best["distance_xy"]:
                best = candidate

    return best


# =========================================================
# MODEL EDGE INVENTORY
# =========================================================

def get_all_model_edges(shape):
    """
    Return unique model edges.
    """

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
# FIND CONNECTING MODEL EDGES
# =========================================================

def find_connecting_edges(
    all_edges,
    point_a,
    point_b,
):
    """
    Find model edges whose endpoints exactly match
    the supplied points.
    """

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
    """
    Remove duplicate geometric edges.
    """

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
# VERTEX GRAPH
# =========================================================

def build_vertex_edge_graph(edges):
    """
    Build:

        vertex -> incident edge indices
    """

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
    """
    Order edges into a closed loop.

    Every vertex must have degree 2.
    """

    edges = unique_edges(edges)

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

    ordered = []
    used = set()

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
# BRIDGE SEARCH
# =========================================================

def find_bridge_candidates(
    edges_a,
    edges_b,
    all_model_edges,
):
    """
    Find symmetric model-edge bridges between the
    boundaries of two opposing planar faces.

    Both endpoint pairing arrangements are tested.
    """

    candidates = []

    for edge_a in edges_a:

        points_a = edge_points(edge_a)

        if len(points_a) != 2:
            continue

        for edge_b in edges_b:

            points_b = edge_points(edge_b)

            if len(points_b) != 2:
                continue

            # -------------------------------------------------
            # SAME PAIRING
            # -------------------------------------------------

            connector1_matches = find_connecting_edges(
                all_model_edges,
                points_a[0],
                points_b[0],
            )

            connector2_matches = find_connecting_edges(
                all_model_edges,
                points_a[1],
                points_b[1],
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

                    candidates.append(
                        {
                            "edge_a": edge_a,
                            "edge_b": edge_b,
                            "connector1": connector1,
                            "connector2": connector2,
                            "len1": len1,
                            "len2": len2,
                            "symmetry_error": abs(
                                len1 - len2
                            ),
                            "total_length":
                                len1 + len2,
                            "pairing": "same",
                        }
                    )

            # -------------------------------------------------
            # CROSS PAIRING
            # -------------------------------------------------

            connector1_matches = find_connecting_edges(
                all_model_edges,
                points_a[0],
                points_b[1],
            )

            connector2_matches = find_connecting_edges(
                all_model_edges,
                points_a[1],
                points_b[0],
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

                    candidates.append(
                        {
                            "edge_a": edge_a,
                            "edge_b": edge_b,
                            "connector1": connector1,
                            "connector2": connector2,
                            "len1": len1,
                            "len2": len2,
                            "symmetry_error": abs(
                                len1 - len2
                            ),
                            "total_length":
                                len1 + len2,
                            "pairing": "cross",
                        }
                    )

    # -----------------------------------------------------
    # REMOVE DUPLICATES
    # -----------------------------------------------------

    unique = []
    seen = set()

    for candidate in candidates:

        key = (
            edge_key(candidate["edge_a"]),
            edge_key(candidate["edge_b"]),
            edge_key(candidate["connector1"]),
            edge_key(candidate["connector2"]),
        )

        if key in seen:
            continue

        seen.add(key)
        unique.append(candidate)

    # -----------------------------------------------------
    # RANK
    # -----------------------------------------------------

    unique.sort(
        key=lambda item: (
            item["symmetry_error"],
            item["total_length"],
        )
    )

    return unique


# =========================================================
# BUILD DYNAMIC PARTING BOUNDARY
# =========================================================

def build_dynamic_parting_boundary(
    shape,
    mold_direction,
):
    """
    Build the dynamic parting boundary for a STEP model.

    Pipeline:

        1. Classify faces
        2. Find opposing planar pair
        3. Extract their boundaries
        4. Search the complete model for bridge edges
        5. Select the most symmetric bridge
        6. Build the completed boundary
        7. Order it into a closed loop
        8. Build and validate a B-Rep wire

    Returns a dictionary containing the complete result.

    Returns None if a suitable opposing planar pair or
    geometric bridge cannot be found.
    """

    classifications, faces = classify_faces(
        shape,
        mold_direction,
    )

    face_edges, edge_faces = (
        build_face_edge_adjacency(shape)
    )

    direct_parting_edges = (
        find_candidate_parting_edges(
            face_edges,
            edge_faces,
            classifications,
        )
    )

    pair = find_opposing_planar_pair(
        faces,
        classifications,
    )

    if pair is None:
        return {
            "success": False,
            "reason": "NO_OPPOSING_PLANAR_PAIR",
            "classifications": classifications,
            "direct_parting_edges":
                direct_parting_edges,
        }

    face_a = pair["face_a"]
    face_b = pair["face_b"]

    edges_a = get_face_edges(
        face_a
    )

    edges_b = get_face_edges(
        face_b
    )

    all_model_edges = get_all_model_edges(
        shape
    )

    bridge_candidates = find_bridge_candidates(
        edges_a,
        edges_b,
        all_model_edges,
    )

    if not bridge_candidates:
        return {
            "success": False,
            "reason": "NO_GEOMETRIC_BRIDGE",
            "classifications": classifications,
            "direct_parting_edges":
                direct_parting_edges,
            "pair": pair,
            "face_a_edges": edges_a,
            "face_b_edges": edges_b,
        }

    best = bridge_candidates[0]

    bridge_edge_a = best["edge_a"]
    bridge_edge_b = best["edge_b"]

    connector1 = best["connector1"]
    connector2 = best["connector2"]

    # -----------------------------------------------------
    # COMPLETE BOUNDARY
    #
    # Keep all edges from both face boundaries except the
    # two boundary edges used as the bridge attachment edges.
    # Then add the two connecting model edges.
    # -----------------------------------------------------

    candidate_edges = unique_edges(
        [
            edge
            for edge in edges_a
            if not edge.IsSame(
                bridge_edge_a
            )
        ]
        +
        [
            edge
            for edge in edges_b
            if not edge.IsSame(
                bridge_edge_b
            )
        ]
        +
        [
            connector1,
            connector2,
        ]
    )

    # -----------------------------------------------------
    # GRAPH VALIDATION
    # -----------------------------------------------------

    graph = build_vertex_edge_graph(
        candidate_edges
    )

    invalid_vertices = [
        (
            vertex,
            len(incident),
        )
        for vertex, incident
        in graph.items()
        if len(incident) != 2
    ]

    if invalid_vertices:

        return {
            "success": False,
            "reason": "INVALID_VERTEX_DEGREES",
            "classifications": classifications,
            "direct_parting_edges":
                direct_parting_edges,
            "pair": pair,
            "bridge": best,
            "candidate_edges": candidate_edges,
            "vertex_graph": graph,
            "invalid_vertices":
                invalid_vertices,
        }

    # -----------------------------------------------------
    # ORDER LOOP
    # -----------------------------------------------------

    ordered_edges = order_loop(
        candidate_edges
    )

    if not ordered_edges:

        return {
            "success": False,
            "reason": "LOOP_ORDERING_FAILED",
            "classifications": classifications,
            "direct_parting_edges":
                direct_parting_edges,
            "pair": pair,
            "bridge": best,
            "candidate_edges": candidate_edges,
            "vertex_graph": graph,
        }

    # -----------------------------------------------------
    # BUILD WIRE
    # -----------------------------------------------------

    builder = (
        BRepBuilderAPI_MakeWire()
    )

    for edge in ordered_edges:

        edge = as_edge(edge)

        if edge is None:

            return {
                "success": False,
                "reason": "INVALID_EDGE_IN_LOOP",
            }

        builder.Add(edge)

    if not builder.IsDone():

        return {
            "success": False,
            "reason": "WIRE_CONSTRUCTION_FAILED",
            "classifications": classifications,
            "direct_parting_edges":
                direct_parting_edges,
            "pair": pair,
            "bridge": best,
            "candidate_edges": candidate_edges,
            "ordered_edges": ordered_edges,
        }

    wire = builder.Wire()

    if not wire.Closed():

        return {
            "success": False,
            "reason": "WIRE_NOT_CLOSED",
            "classifications": classifications,
            "direct_parting_edges":
                direct_parting_edges,
            "pair": pair,
            "bridge": best,
            "candidate_edges": candidate_edges,
            "ordered_edges": ordered_edges,
            "wire": wire,
        }

    # -----------------------------------------------------
    # FINAL RESULT
    # -----------------------------------------------------

    return {
        "success": True,

        "classifications":
            classifications,

        "direct_parting_edges":
            direct_parting_edges,

        "pair":
            pair,

        "face_a_id":
            pair["face_a_id"],

        "face_b_id":
            pair["face_b_id"],

        "face_a":
            face_a,

        "face_b":
            face_b,

        "face_a_edges":
            edges_a,

        "face_b_edges":
            edges_b,

        "bridge":
            best,

        "bridge_edge_a":
            bridge_edge_a,

        "bridge_edge_b":
            bridge_edge_b,

        "connector1":
            connector1,

        "connector2":
            connector2,

        "candidate_edges":
            candidate_edges,

        "ordered_edges":
            ordered_edges,

        "wire":
            wire,

        "closed":
            True,

        "symmetry_error":
            best["symmetry_error"],

        "connector_length":
            best["total_length"],
    }


# =========================================================
# SIMPLE SUMMARY
# =========================================================

def summarize_parting_boundary(result):
    """
    Produce a small human-readable summary from the result.
    """

    if result is None:
        return {
            "success": False,
            "reason": "NO_RESULT",
        }

    summary = {
        "success":
            result.get("success", False),

        "reason":
            result.get("reason"),

        "face_a_id":
            result.get("face_a_id"),

        "face_b_id":
            result.get("face_b_id"),

        "candidate_edge_count":
            len(
                result.get(
                    "candidate_edges",
                    [],
                )
            ),

        "ordered_edge_count":
            len(
                result.get(
                    "ordered_edges",
                    [],
                )
            ),

        "closed":
            result.get(
                "closed",
                False,
            ),

        "symmetry_error":
            result.get(
                "symmetry_error"
            ),
    }

    return summary