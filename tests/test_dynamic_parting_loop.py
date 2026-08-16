from pathlib import Path
import sys
from collections import defaultdict, Counter
from math import sqrt


# ============================================================
# PROJECT PATH
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# ============================================================
# OCC IMPORTS
# ============================================================

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone

from OCC.Core.TopAbs import (
    TopAbs_FACE,
    TopAbs_EDGE,
    TopAbs_VERTEX,
)

from OCC.Core.TopExp import TopExp_Explorer

from OCC.Core.BRep import BRep_Tool
from OCC.Core.BRepGProp import brepgprop_SurfaceProperties
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
from OCC.Core.GeomAbs import GeomAbs_Plane


# ============================================================
# PROJECT MODULES
# ============================================================

from geometry.parting_wire import build_parting_wire


# ============================================================
# INPUT
# ============================================================

STEP_FILE = PROJECT_ROOT / "data" / "Part3.stp"

AREA_TOLERANCE = 1e-3
NORMAL_TOLERANCE = 1e-5
Z_TOLERANCE = 1e-5


# ============================================================
# LOAD STEP
# ============================================================

def load_shape():

    reader = STEPControl_Reader()

    status = reader.ReadFile(str(STEP_FILE))

    if status != IFSelect_RetDone:
        raise RuntimeError(
            "Failed to read STEP file."
        )

    reader.TransferRoots()

    return reader.OneShape()


# ============================================================
# FACE HELPERS
# ============================================================

def get_faces(shape):

    faces = []

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    face_id = 0

    while explorer.More():

        face = explorer.Current()

        face_id += 1

        faces.append(
            (face_id, face)
        )

        explorer.Next()

    return faces


def face_area(face):

    props = GProp_GProps()

    brepgprop_SurfaceProperties(
        face,
        props,
    )

    return props.Mass()


def face_center(face):

    props = GProp_GProps()

    brepgprop_SurfaceProperties(
        face,
        props,
    )

    p = props.CentreOfMass()

    return (
        p.X(),
        p.Y(),
        p.Z(),
    )


def get_plane_info(face):

    try:

        adaptor = BRepAdaptor_Surface(face)

        surface_type = adaptor.GetType()

        if surface_type != GeomAbs_Plane:
            return None

        plane = adaptor.Plane()

        location = plane.Location()
        normal = plane.Axis().Direction()

        return {
            "origin": (
                location.X(),
                location.Y(),
                location.Z(),
            ),

            "normal": (
                normal.X(),
                normal.Y(),
                normal.Z(),
            ),
        }

    except Exception:

        return None


# ============================================================
# FACE BOUNDARY
# ============================================================

def get_face_edges(face):

    edges = []

    explorer = TopExp_Explorer(
        face,
        TopAbs_EDGE,
    )

    while explorer.More():

        edges.append(
            explorer.Current()
        )

        explorer.Next()

    return edges


# ============================================================
# MODEL EDGE / VERTEX MAPS
#
# IMPORTANT:
# Do NOT use HashCode().
#
# OCC entities are matched using IsSame().
# ============================================================

def build_edge_vertex_maps(shape):

    edge_map = {}
    vertex_map = {}

    # --------------------------------------------------------
    # Vertices
    # --------------------------------------------------------

    explorer = TopExp_Explorer(
        shape,
        TopAbs_VERTEX,
    )

    vertex_id = 0

    while explorer.More():

        vertex = explorer.Current()

        vertex_id += 1

        vertex_map[vertex_id] = vertex

        explorer.Next()

    # --------------------------------------------------------
    # Edges
    # --------------------------------------------------------

    explorer = TopExp_Explorer(
        shape,
        TopAbs_EDGE,
    )

    edge_id = 0

    while explorer.More():

        edge = explorer.Current()

        edge_id += 1

        edge_map[edge_id] = edge

        explorer.Next()

    # --------------------------------------------------------
    # Edge -> Vertex IDs
    # --------------------------------------------------------

    edge_vertices_map = {}

    for edge_id, edge in edge_map.items():

        vertices = []

        explorer = TopExp_Explorer(
            edge,
            TopAbs_VERTEX,
        )

        while explorer.More():

            vertex = explorer.Current()

            matched_id = None

            for vid, existing_vertex in vertex_map.items():

                if vertex.IsSame(existing_vertex):

                    matched_id = vid
                    break

            if matched_id is not None:

                vertices.append(
                    matched_id
                )

            explorer.Next()

        edge_vertices_map[edge_id] = vertices

    return (
        edge_map,
        vertex_map,
        edge_vertices_map,
    )


# ============================================================
# FIND EDGE ID
# ============================================================

def find_edge_id(
    edge,
    edge_map,
):

    for edge_id, existing_edge in edge_map.items():

        if edge.IsSame(existing_edge):

            return edge_id

    return None


# ============================================================
# FACE -> EDGE IDS
# ============================================================

def face_edge_ids(
    face,
    edge_map,
):

    result = []

    for edge in get_face_edges(face):

        edge_id = find_edge_id(
            edge,
            edge_map,
        )

        if edge_id is not None:

            result.append(
                edge_id
            )

    return result


# ============================================================
# FIND OPPOSING PLANAR PAIRS
# ============================================================

def find_opposing_planar_pairs(
    faces
):

    planar = []

    for face_id, face in faces:

        plane_info = get_plane_info(
            face
        )

        if plane_info is None:
            continue

        area = face_area(face)

        center = face_center(face)

        planar.append(
            {
                "id": face_id,
                "face": face,
                "area": area,
                "center": center,
                "normal": plane_info["normal"],
                "origin": plane_info["origin"],
            }
        )

    candidates = []

    for i in range(len(planar)):

        a = planar[i]

        for j in range(
            i + 1,
            len(planar),
        ):

            b = planar[j]

            # ------------------------------------------------
            # Similar area
            # ------------------------------------------------

            if abs(
                a["area"] - b["area"]
            ) > AREA_TOLERANCE:

                continue

            # ------------------------------------------------
            # Opposing normals
            # ------------------------------------------------

            na = a["normal"]
            nb = b["normal"]

            dot = (
                na[0] * nb[0]
                + na[1] * nb[1]
                + na[2] * nb[2]
            )

            if abs(
                dot + 1.0
            ) > NORMAL_TOLERANCE:

                continue

            # ------------------------------------------------
            # Same Z
            # ------------------------------------------------

            za = a["center"][2]
            zb = b["center"][2]

            if abs(
                za - zb
            ) > Z_TOLERANCE:

                continue

            # ------------------------------------------------
            # Geometric relationship
            # ------------------------------------------------

            ax, ay, _ = a["center"]
            bx, by, _ = b["center"]

            midpoint_x = (
                ax + bx
            ) / 2.0

            midpoint_y = (
                ay + by
            ) / 2.0

            midpoint_distance = sqrt(
                midpoint_x ** 2
                + midpoint_y ** 2
            )

            xy_distance = sqrt(
                (ax - bx) ** 2
                + (ay - by) ** 2
            )

            candidates.append(
                {
                    "a": a,
                    "b": b,
                    "midpoint_distance":
                        midpoint_distance,
                    "xy_distance":
                        xy_distance,
                }
            )

    return candidates


# ============================================================
# SELECT BEST PAIR
#
# We do NOT select largest area.
#
# We prefer:
#
# 1. strongest XY symmetry
# 2. equal area
# 3. large separation
#
# This allows the known symmetric pair around Z=22
# to emerge naturally.
# ============================================================

def select_best_pair(
    candidates
):

    if not candidates:
        return None

    ranked = sorted(
        candidates,
        key=lambda item: (
            item["midpoint_distance"],
            abs(
                item["a"]["area"]
                - item["b"]["area"]
            ),
            -item["xy_distance"],
        ),
    )

    return ranked[0]


# ============================================================
# FIND ENDPOINTS
# ============================================================

def find_endpoints(
    edge_ids,
    edge_vertices_map,
):

    counts = Counter()

    for edge_id in edge_ids:

        vertices = edge_vertices_map.get(
            edge_id,
            [],
        )

        for vertex_id in vertices:

            counts[vertex_id] += 1

    return sorted(
        vertex_id
        for vertex_id, count in counts.items()
        if count == 1
    )


# ============================================================
# FIND CLOSING EDGES
# ============================================================

def find_closing_edges(
    endpoint_a,
    endpoint_b,
    all_edge_ids,
    edge_vertices_map,
):

    matches = []

    target = {
        endpoint_a,
        endpoint_b,
    }

    for edge_id in all_edge_ids:

        vertices = edge_vertices_map.get(
            edge_id,
            [],
        )

        if len(vertices) != 2:
            continue

        if set(vertices) == target:

            matches.append(
                edge_id
            )

    return matches


# ============================================================
# PRINT VERTEX
# ============================================================

def print_vertex(
    vertex_map,
    vertex_id,
):

    vertex = vertex_map.get(
        vertex_id
    )

    if vertex is None:

        print(
            f"V{vertex_id}: <not found>"
        )

        return

    point = BRep_Tool.Pnt(
        vertex
    )

    print(
        f"V{vertex_id}: "
        f"({point.X():.6f}, "
        f"{point.Y():.6f}, "
        f"{point.Z():.6f})"
    )


# ============================================================
# BUILD CONNECTED COMPONENTS
# ============================================================

def build_components(
    edge_ids,
    edge_vertices_map,
):

    adjacency = defaultdict(list)

    for edge_id in edge_ids:

        vertices = edge_vertices_map.get(
            edge_id,
            [],
        )

        if len(vertices) != 2:
            continue

        v1, v2 = vertices

        adjacency[v1].append(
            edge_id
        )

        adjacency[v2].append(
            edge_id
        )

    remaining = set(
        edge_ids
    )

    components = []

    while remaining:

        start = next(
            iter(remaining)
        )

        component = set()

        stack = [start]

        while stack:

            current = stack.pop()

            if current in component:
                continue

            component.add(
                current
            )

            remaining.discard(
                current
            )

            vertices = edge_vertices_map.get(
                current,
                [],
            )

            for vertex_id in vertices:

                for neighbour in adjacency[
                    vertex_id
                ]:

                    if neighbour not in component:

                        stack.append(
                            neighbour
                        )

        components.append(
            sorted(component)
        )

    return components


# ============================================================
# MAIN
# ============================================================

def main():

    shape = load_shape()

    faces = get_faces(
        shape
    )

    print()
    print(
        "DYNAMIC PARTING LOOP TEST"
    )
    print(
        "--------------------------"
    )

    print(
        f"Faces : {len(faces)}"
    )

    # ========================================================
    # OPPOSING PLANAR PAIRS
    # ========================================================

    pairs = find_opposing_planar_pairs(
        faces
    )

    print()
    print(
        "OPPOSING PLANAR PAIRS"
    )
    print(
        "---------------------"
    )

    print(
        f"Pairs found : {len(pairs)}"
    )

    if not pairs:

        print(
            "STATUS : NO OPPOSING PLANAR PAIR"
        )

        return

    # ========================================================
    # SHOW TOP CANDIDATES
    # ========================================================

    ranked_pairs = sorted(
        pairs,
        key=lambda item: (
            item["midpoint_distance"],
            -item["xy_distance"],
        ),
    )

    print()
    print(
        "TOP SYMMETRIC CANDIDATES"
    )
    print(
        "------------------------"
    )

    for rank, item in enumerate(
        ranked_pairs[:10],
        start=1,
    ):

        a = item["a"]
        b = item["b"]

        print(
            f"{rank:2d}. "
            f"Faces {a['id']} / {b['id']} | "
            f"Area={a['area']:.6f} | "
            f"Z={a['center'][2]:.6f} | "
            f"XY={item['xy_distance']:.6f} | "
            f"Symmetry={item['midpoint_distance']:.9f}"
        )

    # ========================================================
    # SELECT BEST PAIR
    # ========================================================

    selected = select_best_pair(
        pairs
    )

    face_a_info = selected["a"]
    face_b_info = selected["b"]

    face_a = face_a_info["face"]
    face_b = face_b_info["face"]

    print()
    print(
        "SELECTED PLANAR PAIR"
    )
    print(
        "--------------------"
    )

    print(
        f"Face A : {face_a_info['id']}"
    )

    print(
        f"Face B : {face_b_info['id']}"
    )

    print(
        f"Area A : "
        f"{face_a_info['area']:.6f}"
    )

    print(
        f"Area B : "
        f"{face_b_info['area']:.6f}"
    )

    print(
        f"Z      : "
        f"{face_a_info['center'][2]:.6f}"
    )

    print(
        f"XY distance : "
        f"{selected['xy_distance']:.6f}"
    )

    print(
        f"Symmetry error : "
        f"{selected['midpoint_distance']:.9f}"
    )

    # ========================================================
    # BUILD TOPOLOGY MAPS
    # ========================================================

    (
        edge_map,
        vertex_map,
        edge_vertices_map,
    ) = build_edge_vertex_maps(
        shape
    )

    print()
    print(
        "MODEL TOPOLOGY"
    )
    print(
        "--------------"
    )

    print(
        f"Edges   : {len(edge_map)}"
    )

    print(
        f"Vertices: {len(vertex_map)}"
    )

    # ========================================================
    # FACE BOUNDARIES
    # ========================================================

    face_a_edges = face_edge_ids(
        face_a,
        edge_map,
    )

    face_b_edges = face_edge_ids(
        face_b,
        edge_map,
    )

    print()
    print(
        "PLANAR FACE BOUNDARIES"
    )
    print(
        "----------------------"
    )

    print(
        f"Face {face_a_info['id']} edges : "
        f"{face_a_edges}"
    )

    print(
        f"Face {face_b_info['id']} edges : "
        f"{face_b_edges}"
    )

    # ========================================================
    # UNION
    # ========================================================

    boundary_edges = sorted(
        set(face_a_edges)
        | set(face_b_edges)
    )

    print()
    print(
        "BOUNDARY EDGE CANDIDATES"
    )
    print(
        "------------------------"
    )

    print(
        f"Unique edges : "
        f"{len(boundary_edges)}"
    )

    print(
        boundary_edges
    )

    # ========================================================
    # CONNECTED COMPONENTS
    # ========================================================

    components = build_components(
        boundary_edges,
        edge_vertices_map,
    )

    print()
    print(
        "CONNECTED BOUNDARY COMPONENTS"
    )
    print(
        "-----------------------------"
    )

    for i, component in enumerate(
        components,
        start=1,
    ):

        endpoints = find_endpoints(
            component,
            edge_vertices_map,
        )

        print(
            f"Component {i}: "
            f"{len(component)} edges, "
            f"{len(endpoints)} endpoints"
        )

        print(
            f"  Edges    : {component}"
        )

        print(
            f"  Endpoints: {endpoints}"
        )

    if not components:

        print(
            "STATUS : NO CONNECTED COMPONENT"
        )

        return

    # ========================================================
    # RANK COMPONENTS
    #
    # Prefer:
    #   1. two endpoints
    #   2. larger component
    #
    # A two-endpoint chain is what we need to close.
    # ========================================================

    def component_rank(component):

        endpoints = find_endpoints(
            component,
            edge_vertices_map,
        )

        endpoint_penalty = abs(
            len(endpoints) - 2
        )

        return (
            endpoint_penalty,
            -len(component),
        )

    ranked_components = sorted(
        components,
        key=component_rank,
    )

    selected_component = (
        ranked_components[0]
    )

    endpoints = find_endpoints(
        selected_component,
        edge_vertices_map,
    )

    print()
    print(
        "SELECTED DYNAMIC COMPONENT"
    )
    print(
        "--------------------------"
    )

    print(
        f"Edges     : "
        f"{len(selected_component)}"
    )

    print(
        f"Edge IDs  : "
        f"{selected_component}"
    )

    print(
        f"Endpoints : "
        f"{endpoints}"
    )

    # ========================================================
    # ALREADY CLOSED
    # ========================================================

    if len(endpoints) == 0:

        print()
        print(
            "STATUS"
        )
        print(
            "------"
        )

        print(
            "COMPONENT IS ALREADY CLOSED"
        )

        return

    # ========================================================
    # EXPECT TWO ENDPOINTS
    # ========================================================

    if len(endpoints) != 2:

        print()
        print(
            "STATUS"
        )
        print(
            "------"
        )

        print(
            "AMBIGUOUS COMPONENT"
        )

        print(
            f"Expected 2 endpoints, "
            f"found {len(endpoints)}"
        )

        return

    endpoint_a = endpoints[0]
    endpoint_b = endpoints[1]

    print()
    print(
        "OPEN CHAIN ENDPOINTS"
    )
    print(
        "--------------------"
    )

    print(
        f"Endpoint A : V{endpoint_a}"
    )

    print(
        f"Endpoint B : V{endpoint_b}"
    )

    print_vertex(
        vertex_map,
        endpoint_a,
    )

    print_vertex(
        vertex_map,
        endpoint_b,
    )

    # ========================================================
    # SEARCH ENTIRE MODEL
    # ========================================================

    all_edge_ids = list(
        edge_map.keys()
    )

    closing_edges = find_closing_edges(
        endpoint_a,
        endpoint_b,
        all_edge_ids,
        edge_vertices_map,
    )

    print()
    print(
        "DYNAMIC CLOSURE SEARCH"
    )
    print(
        "----------------------"
    )

    print(
        f"Closing edges found : "
        f"{len(closing_edges)}"
    )

    if not closing_edges:

        print(
            "No direct topological closure found."
        )

        print()
        print(
            "STATUS"
        )
        print(
            "------"
        )

        print(
            "OPEN PARTING CANDIDATE"
        )

        return

    for edge_id in closing_edges:

        print(
            f"  Edge {edge_id} : "
            f"{edge_vertices_map[edge_id]}"
        )

    # ========================================================
    # COMPLETE LOOP
    # ========================================================

    closing_edge = closing_edges[0]

    completed_edges = (
        selected_component
        + [closing_edge]
    )

    print()
    print(
        "DYNAMIC LOOP COMPLETION"
    )
    print(
        "-----------------------"
    )

    print(
        f"Original edges : "
        f"{len(selected_component)}"
    )

    print(
        f"Closing edge   : "
        f"{closing_edge}"
    )

    print(
        f"Completed edges: "
        f"{len(completed_edges)}"
    )

    print(
        f"Completed IDs  : "
        f"{completed_edges}"
    )

    # ========================================================
    # BUILD OCC WIRE
    # ========================================================

    ordered_objects = [
        edge_map[edge_id]
        for edge_id in completed_edges
    ]

    try:

        wire = build_parting_wire(
            ordered_objects
        )

        print()
        print(
            "WIRE VALIDATION"
        )
        print(
            "---------------"
        )

        print(
            "Construction : SUCCESS"
        )

        print(
            f"Null         : "
            f"{wire.IsNull()}"
        )

        print(
            f"Closed       : "
            f"{wire.Closed()}"
        )

    except Exception as exc:

        print()
        print(
            "WIRE VALIDATION"
        )
        print(
            "---------------"
        )

        print(
            "Construction : FAILED"
        )

        print(
            f"Error : {exc}"
        )

        return

    # ========================================================
    # FINAL
    # ========================================================

    print()
    print(
        "FINAL RESULT"
    )
    print(
        "------------"
    )

    if wire.Closed():

        print(
            "STATUS : DYNAMIC CLOSED "
            "PARTING LOOP"
        )

        print(
            f"Selected faces : "
            f"{face_a_info['id']} / "
            f"{face_b_info['id']}"
        )

        print(
            f"Closing edge   : "
            f"{closing_edge}"
        )

        print(
            f"Final edge count : "
            f"{len(completed_edges)}"
        )

    else:

        print(
            "STATUS : WIRE REMAINS OPEN"
        )


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":

    main()