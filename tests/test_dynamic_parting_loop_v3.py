from pathlib import Path
import sys
import math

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

from OCC.Core.BRepBuilderAPI import (
    BRepBuilderAPI_MakeWire,
)

from OCC.Core.BRep import BRep_Tool

from geometry.topology import build_face_edge_adjacency
from geometry.normal_sampler import sample_face_normals

from analysis.parting_edges import (
    classify_face_normals,
    find_candidate_parting_edges,
)


STEP_FILE = (
    PROJECT_ROOT
    / "data"
    / "Part3.stp"
)

MOLD_DIRECTION = [0.0, 0.0, 1.0]


# ============================================================
# LOAD MODEL
# ============================================================

def load_shape():

    reader = STEPControl_Reader()

    status = reader.ReadFile(
        str(STEP_FILE)
    )

    if status != IFSelect_RetDone:
        raise RuntimeError(
            "Could not read STEP file."
        )

    reader.TransferRoots()

    return reader.OneShape()


# ============================================================
# FACE MAP
# ============================================================

def build_face_map(shape):

    face_map = {}

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    face_id = 0

    while explorer.More():

        face_id += 1

        face_map[face_id] = topods.Face(
            explorer.Current()
        )

        explorer.Next()

    return face_map


# ============================================================
# FACE CLASSIFICATION
# ============================================================

def classify_faces(shape):

    classifications = {}

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    face_id = 0

    while explorer.More():

        face_id += 1

        face = topods.Face(
            explorer.Current()
        )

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

        explorer.Next()

    return classifications


# ============================================================
# FACE AREA
# ============================================================

def face_area(face):

    from OCC.Core.GProp import GProp_GProps
    from OCC.Core.BRepGProp import brepgprop

    props = GProp_GProps()

    brepgprop.SurfaceProperties(
        face,
        props,
    )

    return props.Mass()


# ============================================================
# FACE CENTER
# ============================================================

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


# ============================================================
# FACE NORMAL
# ============================================================

def face_normal(face):

    from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
    from OCC.Core.GeomAbs import GeomAbs_Plane

    surface = BRepAdaptor_Surface(
        face
    )

    if surface.GetType() != GeomAbs_Plane:
        return None

    direction = (
        surface
        .Plane()
        .Axis()
        .Direction()
    )

    return (
        direction.X(),
        direction.Y(),
        direction.Z(),
    )


# ============================================================
# FIND SEED FACES
# ============================================================

def find_seed_faces(
    candidate_edges,
    edge_faces,
    classifications,
):

    seed_faces = set()

    direct_edges = []

    for edge_id in candidate_edges:

        faces = edge_faces.get(
            edge_id,
            [],
        )

        if len(faces) != 2:
            continue

        c1 = classifications.get(
            faces[0],
            0,
        )

        c2 = classifications.get(
            faces[1],
            0,
        )

        if {c1, c2} == {-1, 1}:

            direct_edges.append(
                edge_id
            )

            if c1 == 1:
                seed_faces.add(
                    faces[0]
                )
            else:
                seed_faces.add(
                    faces[1]
                )

    return (
        sorted(seed_faces),
        direct_edges,
    )


# ============================================================
# FIND OPPOSING PLANAR PAIR
# ============================================================

def find_opposing_pair(
    seed_faces,
    face_map,
):

    candidates = []

    for i in range(
        len(seed_faces)
    ):

        face_a_id = seed_faces[i]

        face_a = face_map[
            face_a_id
        ]

        normal_a = face_normal(
            face_a
        )

        if normal_a is None:
            continue

        area_a = face_area(
            face_a
        )

        center_a = face_center(
            face_a
        )

        for j in range(
            i + 1,
            len(seed_faces),
        ):

            face_b_id = seed_faces[j]

            face_b = face_map[
                face_b_id
            ]

            normal_b = face_normal(
                face_b
            )

            if normal_b is None:
                continue

            area_b = face_area(
                face_b
            )

            center_b = face_center(
                face_b
            )

            dot = sum(
                normal_a[k]
                * normal_b[k]
                for k in range(3)
            )

            area_error = abs(
                area_a - area_b
            )

            # We want:
            # opposing normals
            # equal area

            candidates.append(
                (
                    area_error,
                    -abs(dot),
                    face_a_id,
                    face_b_id,
                    center_a,
                    center_b,
                )
            )

    if not candidates:
        return None

    candidates.sort()

    best = candidates[0]

    return (
        best[2],
        best[3],
    )


# ============================================================
# GET ACTUAL EDGE OBJECTS FROM FACE
# ============================================================

def get_face_edge_objects(face):

    edges = []

    explorer = TopExp_Explorer(
        face,
        TopAbs_EDGE,
    )

    while explorer.More():

        edge = topods.Edge(
            explorer.Current()
        )

        edges.append(edge)

        explorer.Next()

    return edges


# ============================================================
# EDGE VERTICES
# ============================================================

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


# ============================================================
# VERTEX KEY
# ============================================================

def vertex_key(vertex):

    p = BRep_Tool.Pnt(
        vertex
    )

    return (
        round(p.X(), 7),
        round(p.Y(), 7),
        round(p.Z(), 7),
    )


# ============================================================
# EDGE KEY
# ============================================================

def edge_key(edge):

    vertices = get_edge_vertices(
        edge
    )

    keys = [
        vertex_key(v)
        for v in vertices
    ]

    keys.sort()

    return tuple(keys)


# ============================================================
# REMOVE DUPLICATE EDGES
# ============================================================

def unique_edges(edges):

    result = []

    seen = set()

    for edge in edges:

        key = edge_key(
            edge
        )

        if key in seen:
            continue

        seen.add(key)

        result.append(
            edge
        )

    return result


# ============================================================
# ORDER EDGES INTO CONTINUOUS CHAIN
# ============================================================

def order_edges(edges):

    if not edges:
        return []

    remaining = list(
        edges
    )

    ordered = [
        remaining.pop(0)
    ]

    while remaining:

        last_edge = ordered[-1]

        last_vertices = get_edge_vertices(
            last_edge
        )

        last_keys = {
            vertex_key(v)
            for v in last_vertices
        }

        found_index = None

        for i, edge in enumerate(
            remaining
        ):

            vertices = get_edge_vertices(
                edge
            )

            keys = {
                vertex_key(v)
                for v in vertices
            }

            if last_keys & keys:

                found_index = i

                break

        if found_index is None:

            break

        ordered.append(
            remaining.pop(
                found_index
            )
        )

    return ordered


# ============================================================
# PRINT EDGE
# ============================================================

def print_edge_info(
    index,
    edge,
):

    vertices = get_edge_vertices(
        edge
    )

    coords = []

    for vertex in vertices:

        p = BRep_Tool.Pnt(
            vertex
        )

        coords.append(
            (
                round(p.X(), 6),
                round(p.Y(), 6),
                round(p.Z(), 6),
            )
        )

    print(
        f"{index:2d}. "
        f"{coords}"
    )


# ============================================================
# MAIN
# ============================================================

def main():

    print()
    print(
        "DYNAMIC PARTING LOOP V3"
    )
    print(
        "-----------------------"
    )

    shape = load_shape()

    face_map = build_face_map(
        shape
    )

    face_edges, edge_faces = (
        build_face_edge_adjacency(
            shape
        )
    )

    classifications = classify_faces(
        shape
    )

    print(
        f"Faces : {len(face_map)}"
    )

    print()

    # --------------------------------------------------------
    # DIRECT PARTING EDGES
    # --------------------------------------------------------

    candidate_edges = (
        find_candidate_parting_edges(
            face_edges,
            edge_faces,
            classifications,
        )
    )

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
        f"IDs   : {sorted(candidate_edges)}"
    )

    # --------------------------------------------------------
    # SEED FACES
    # --------------------------------------------------------

    seed_faces, direct_edges = (
        find_seed_faces(
            candidate_edges,
            edge_faces,
            classifications,
        )
    )

    print()
    print(
        "SEED FACES"
    )

    print(
        "----------"
    )

    print(
        f"Faces : {seed_faces}"
    )

    # --------------------------------------------------------
    # OPPOSING PAIR
    # --------------------------------------------------------

    pair = find_opposing_pair(
        seed_faces,
        face_map,
    )

    if pair is None:

        print()
        print(
            "STATUS : NO OPPOSING PLANAR PAIR"
        )

        return

    face_a_id, face_b_id = pair

    face_a = face_map[
        face_a_id
    ]

    face_b = face_map[
        face_b_id
    ]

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
        f"Area A : "
        f"{face_area(face_a):.6f}"
    )

    print(
        f"Area B : "
        f"{face_area(face_b):.6f}"
    )

    # --------------------------------------------------------
    # ACTUAL TOPOLOGICAL EDGE OBJECTS
    # --------------------------------------------------------

    edges_a = get_face_edge_objects(
        face_a
    )

    edges_b = get_face_edge_objects(
        face_b
    )

    print()
    print(
        "FACE BOUNDARY OBJECTS"
    )

    print(
        "---------------------"
    )

    print(
        f"Face {face_a_id} edges : "
        f"{len(edges_a)}"
    )

    print(
        f"Face {face_b_id} edges : "
        f"{len(edges_b)}"
    )

    # --------------------------------------------------------
    # UNION
    # --------------------------------------------------------

    combined = (
        edges_a +
        edges_b
    )

    combined = unique_edges(
        combined
    )

    print()
    print(
        "UNIQUE BOUNDARY"
    )

    print(
        "----------------"
    )

    print(
        f"Total edges : "
        f"{len(combined)}"
    )

    # --------------------------------------------------------
    # ORDER
    # --------------------------------------------------------

    ordered = order_edges(
        combined
    )

    print()
    print(
        "ORDERED BOUNDARY"
    )

    print(
        "-----------------"
    )

    print(
        f"Ordered edges : "
        f"{len(ordered)}"
    )

    for i, edge in enumerate(
        ordered,
        1,
    ):

        print_edge_info(
            i,
            edge,
        )

    # --------------------------------------------------------
    # WIRE
    # --------------------------------------------------------

    builder = (
        BRepBuilderAPI_MakeWire()
    )

    for edge in ordered:

        builder.Add(
            edge
        )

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

        print()
        print(
            "This means the selected "
            "face boundaries are correct, "
            "but their edge orientations/order "
            "need to be resolved."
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
            "STATUS : CLOSED DYNAMIC "
            "PARTING LOOP"
        )

    else:

        print(
            "STATUS : OPEN DYNAMIC "
            "PARTING BOUNDARY"
        )


if __name__ == "__main__":
    main()