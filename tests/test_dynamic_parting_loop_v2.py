from pathlib import Path
import sys
from collections import defaultdict

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import (
    TopAbs_FACE,
    TopAbs_EDGE,
)
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopoDS import topods
from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeWire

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


# ------------------------------------------------------------
# LOAD STEP
# ------------------------------------------------------------

def load_shape():

    reader = STEPControl_Reader()

    if reader.ReadFile(str(STEP_FILE)) != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()

    return reader.OneShape()


# ------------------------------------------------------------
# BUILD FACE MAP
# ------------------------------------------------------------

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


# ------------------------------------------------------------
# CLASSIFY FACES
# ------------------------------------------------------------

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


# ------------------------------------------------------------
# EDGE OBJECT MAP
# ------------------------------------------------------------

def build_edge_map(shape):

    edge_map = {}

    explorer = TopExp_Explorer(
        shape,
        TopAbs_EDGE,
    )

    edge_id = 0

    while explorer.More():

        edge_id += 1

        edge_map[edge_id] = topods.Edge(
            explorer.Current()
        )

        explorer.Next()

    return edge_map


# ------------------------------------------------------------
# FACE -> BOUNDARY EDGES
# ------------------------------------------------------------

def get_face_boundary_edges(
    face,
    face_edges,
):

    # face_edges is normally keyed using
    # the project's canonical face IDs.

    return list(face_edges)


# ------------------------------------------------------------
# FACE AREA
# ------------------------------------------------------------

def face_area(face):

    from OCC.Core.GProp import GProp_GProps
    from OCC.Core.BRepGProp import brepgprop

    props = GProp_GProps()

    brepgprop.SurfaceProperties(
        face,
        props,
    )

    return props.Mass()


# ------------------------------------------------------------
# FACE NORMAL
# ------------------------------------------------------------

def face_normal(face):

    from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
    from OCC.Core.GeomAbs import GeomAbs_Plane
    from OCC.Core.gp import gp_Pnt2d

    surface = BRepAdaptor_Surface(face)

    if surface.GetType() != GeomAbs_Plane:

        return None

    plane = surface.Plane()

    direction = plane.Axis().Direction()

    return (
        direction.X(),
        direction.Y(),
        direction.Z(),
    )


# ------------------------------------------------------------
# FACE CENTROID
# ------------------------------------------------------------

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


# ------------------------------------------------------------
# FIND POSITIVE FACES TOUCHING
# DIRECT +/- EDGES
# ------------------------------------------------------------

def find_seed_faces(
    candidate_edges,
    edge_faces,
    classifications,
):

    seed_faces = set()

    direct_edges = []

    for edge_id in candidate_edges:

        faces = edge_faces.get(edge_id, [])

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

            positive_face = (
                faces[0]
                if c1 == 1
                else faces[1]
            )

            seed_faces.add(
                positive_face
            )

    return (
        sorted(seed_faces),
        direct_edges,
    )


# ------------------------------------------------------------
# FIND OPPOSING PLANAR PAIR
# ------------------------------------------------------------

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
                normal_a[k] *
                normal_b[k]
                for k in range(3)
            )

            area_error = abs(
                area_a - area_b
            )

            z_error = abs(
                center_a[2] -
                center_b[2]
            )

            candidates.append(
                (
                    area_error,
                    z_error,
                    -abs(dot),
                    face_a_id,
                    face_b_id,
                )
            )

    if not candidates:
        return None

    candidates.sort()

    best = candidates[0]

    return (
        best[3],
        best[4],
    )


# ------------------------------------------------------------
# GET FACE BOUNDARY EDGE IDS
# ------------------------------------------------------------

def get_face_edges(
    target_face_id,
    face_map,
    edge_map,
):

    target_face = face_map[
        target_face_id
    ]

    result = []

    explorer = TopExp_Explorer(
        target_face,
        TopAbs_EDGE,
    )

    while explorer.More():

        target_edge = topods.Edge(
            explorer.Current()
        )

        # Find canonical edge ID by identity
        # through the edge map.

        for edge_id, edge in edge_map.items():

            if target_edge.IsSame(edge):

                result.append(
                    edge_id
                )

                break

        explorer.Next()

    return result


# ------------------------------------------------------------
# BUILD CLOSED WIRE
# ------------------------------------------------------------

def build_wire(
    edge_ids,
    edge_map,
):

    builder = BRepBuilderAPI_MakeWire()

    for edge_id in edge_ids:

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
    print(
        "DYNAMIC PARTING LOOP V2"
    )
    print(
        "-----------------------"
    )

    shape = load_shape()

    face_map = build_face_map(
        shape
    )

    edge_map = build_edge_map(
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

    print(
        f"Edges : {len(edge_map)}"
    )

    print()
    print(
        "FACE CLASSIFICATION"
    )
    print(
        "-------------------"
    )

    print(
        f"+1 : {sum(c == 1 for c in classifications.values())}"
    )

    print(
        f" 0 : {sum(c == 0 for c in classifications.values())}"
    )

    print(
        f"-1 : {sum(c == -1 for c in classifications.values())}"
    )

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
        "SEED POSITIVE FACES"
    )
    print(
        "-------------------"
    )

    print(
        f"Faces : {seed_faces}"
    )

    print(
        f"From direct edges : {direct_edges}"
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
            "STATUS"
        )
        print(
            "------"
        )
        print(
            "Could not identify "
            "an opposing planar pair."
        )

        return

    face_a_id, face_b_id = pair

    print()
    print(
        "DYNAMIC OPPOSING PAIR"
    )
    print(
        "---------------------"
    )

    print(
        f"Face A : {face_a_id}"
    )

    print(
        f"Face B : {face_b_id}"
    )

    print(
        f"Area A : "
        f"{face_area(face_map[face_a_id]):.6f}"
    )

    print(
        f"Area B : "
        f"{face_area(face_map[face_b_id]):.6f}"
    )

    print(
        f"Center A : "
        f"{face_center(face_map[face_a_id])}"
    )

    print(
        f"Center B : "
        f"{face_center(face_map[face_b_id])}"
    )

    # --------------------------------------------------------
    # BOUNDARIES
    # --------------------------------------------------------

    edges_a = get_face_edges(
        face_a_id,
        face_map,
        edge_map,
    )

    edges_b = get_face_edges(
        face_b_id,
        face_map,
        edge_map,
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
        f"{sorted(edges_a)}"
    )

    print(
        f"Face {face_b_id}: "
        f"{sorted(edges_b)}"
    )

    # --------------------------------------------------------
    # UNION
    # --------------------------------------------------------

    loop_edges = sorted(
        set(edges_a) |
        set(edges_b)
    )

    print()
    print(
        "DYNAMIC LOOP"
    )
    print(
        "------------"
    )

    print(
        f"Edges : {len(loop_edges)}"
    )

    print(
        f"IDs   : {loop_edges}"
    )

    # --------------------------------------------------------
    # WIRE
    # --------------------------------------------------------

    wire = build_wire(
        loop_edges,
        edge_map,
    )

    print()
    print(
        "WIRE VALIDATION"
    )
    print(
        "---------------"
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
    # FINAL
    # --------------------------------------------------------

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
            "STATUS : BOUNDARY FOUND "
            "BUT WIRE IS NOT CLOSED"
        )


if __name__ == "__main__":
    main()