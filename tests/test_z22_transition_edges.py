import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from collections import defaultdict

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE, TopAbs_EDGE, TopAbs_VERTEX
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopTools import TopTools_IndexedMapOfShape
from OCC.Core.TopExp import topexp
from OCC.Core.BRep import BRep_Tool

from geometry.normal_sampler import sample_face_normals
from analysis.mold_direction import get_mold_direction
from analysis.parting_edges import classify_face_normals


STEP_FILE = "data/Part3.stp"

TARGET_Z = 22.0
SECTION_Z_BELOW = 21.99
SECTION_Z_ABOVE = 22.01
TOLERANCE = 1e-6

TARGET_FACES = {
    10, 28,
    323, 324, 365, 364,
    368, 327,
    345, 404, 386, 363,
    36, 39,
    326, 367,
}


# ---------------------------------------------------------
# TOPOLOGY
# ---------------------------------------------------------

def build_maps(shape):

    face_map = TopTools_IndexedMapOfShape()
    edge_map = TopTools_IndexedMapOfShape()
    vertex_map = TopTools_IndexedMapOfShape()

    topexp.MapShapes(shape, TopAbs_FACE, face_map)
    topexp.MapShapes(shape, TopAbs_EDGE, edge_map)
    topexp.MapShapes(shape, TopAbs_VERTEX, vertex_map)

    return face_map, edge_map, vertex_map


def get_edge_vertices(edge, vertex_map):

    explorer = TopExp_Explorer(edge, TopAbs_VERTEX)

    vertices = []

    while explorer.More():

        vertex = explorer.Current()

        vertex_id = vertex_map.FindIndex(vertex)

        if vertex_id > 0:
            vertices.append(vertex_id)

        explorer.Next()

    # Remove duplicates while preserving order
    result = []

    for vertex_id in vertices:
        if vertex_id not in result:
            result.append(vertex_id)

    return result


def get_vertex_point(vertex):

    try:
        point = BRep_Tool.Pnt(vertex)
    except AttributeError:
        point = BRep_Tool.Pnt_s(vertex)

    return (
        point.X(),
        point.Y(),
        point.Z(),
    )


def build_edge_faces(shape, face_map, edge_map):

    edge_faces = defaultdict(list)

    for face_id in range(1, face_map.Size() + 1):

        face = face_map.FindKey(face_id)

        explorer = TopExp_Explorer(
            face,
            TopAbs_EDGE,
        )

        seen = set()

        while explorer.More():

            edge = explorer.Current()

            edge_id = edge_map.FindIndex(edge)

            if edge_id > 0 and edge_id not in seen:

                edge_faces[edge_id].append(face_id)
                seen.add(edge_id)

            explorer.Next()

    return edge_faces


# ---------------------------------------------------------
# EDGE GEOMETRY
# ---------------------------------------------------------

def edge_z_range(edge, vertex_map):

    vertex_ids = get_edge_vertices(
        edge,
        vertex_map,
    )

    if not vertex_ids:
        return None

    zs = []

    for vertex_id in vertex_ids:

        vertex = vertex_map.FindKey(vertex_id)

        _, _, z = get_vertex_point(vertex)

        zs.append(z)

    return min(zs), max(zs)


def edge_length(edge):

    try:
        from OCC.Core.GCPnts import GCPnts_AbscissaPoint
        from OCC.Core.BRepAdaptor import BRepAdaptor_Curve

        curve = BRepAdaptor_Curve(edge)

        first = curve.FirstParameter()
        last = curve.LastParameter()

        try:
            return abs(
                GCPnts_AbscissaPoint.Length(
                    curve,
                    first,
                    last,
                )
            )
        except Exception:
            pass

    except Exception:
        pass

    # Fallback: straight-line distance between vertices
    return 0.0


# ---------------------------------------------------------
# FACE CLASSIFICATION
# ---------------------------------------------------------

def classify_all_faces(shape, direction):

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    classifications = {}

    face_id = 0

    while explorer.More():

        face = explorer.Current()

        face_id += 1

        normals = sample_face_normals(
            face,
            3,
            3,
        )

        classifications[face_id] = (
            classify_face_normals(
                normals,
                direction,
            )
        )

        explorer.Next()

    return classifications


# ---------------------------------------------------------
# SECTION-RELATED EDGES
# ---------------------------------------------------------

def edge_touches_z(
    edge,
    vertex_map,
    target_z,
    tolerance=1e-6,
):

    z_range = edge_z_range(
        edge,
        vertex_map,
    )

    if z_range is None:
        return False

    z_min, z_max = z_range

    return (
        z_min - tolerance
        <= target_z
        <= z_max + tolerance
    )


def find_section_edges(
    edge_map,
    vertex_map,
    target_z,
):

    result = []

    for edge_id in range(
        1,
        edge_map.Size() + 1,
    ):

        edge = edge_map.FindKey(edge_id)

        if edge_touches_z(
            edge,
            vertex_map,
            target_z,
        ):
            result.append(edge_id)

    return result


# ---------------------------------------------------------
# PRINT HELPERS
# ---------------------------------------------------------

def face_classification_text(value):

    if value == 1:
        return "+1"

    if value == -1:
        return "-1"

    return "0"


def print_edge(
    edge_id,
    edge_map,
    vertex_map,
    edge_faces,
    classifications,
):

    edge = edge_map.FindKey(edge_id)

    vertex_ids = get_edge_vertices(
        edge,
        vertex_map,
    )

    z_range = edge_z_range(
        edge,
        vertex_map,
    )

    length = edge_length(edge)

    print(
        f"EDGE {edge_id}"
    )

    print(
        f"  Vertices : {vertex_ids}"
    )

    if z_range is not None:

        print(
            f"  Z range  : "
            f"{z_range[0]:.6f} "
            f"to "
            f"{z_range[1]:.6f}"
        )

    print(
        f"  Length   : {length:.6f}"
    )

    for vertex_id in vertex_ids:

        vertex = vertex_map.FindKey(
            vertex_id
        )

        x, y, z = get_vertex_point(
            vertex
        )

        print(
            f"    V{vertex_id}: "
            f"({x:.6f}, "
            f"{y:.6f}, "
            f"{z:.6f})"
        )

    faces = edge_faces.get(
        edge_id,
        [],
    )

    print(
        f"  Faces    : {faces}"
    )

    for face_id in faces:

        classification = classifications.get(
            face_id,
            0,
        )

        marker = ""

        if face_id in TARGET_FACES:
            marker = " <-- TARGET"

        print(
            f"    Face {face_id}: "
            f"class="
            f"{face_classification_text(classification)}"
            f"{marker}"
        )

    print()


# ---------------------------------------------------------
# MAIN
# ---------------------------------------------------------

def main():

    reader = STEPControl_Reader()

    if (
        reader.ReadFile(STEP_FILE)
        != IFSelect_RetDone
    ):
        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    shape = reader.OneShape()

    face_map, edge_map, vertex_map = (
        build_maps(shape)
    )

    edge_faces = build_edge_faces(
        shape,
        face_map,
        edge_map,
    )

    direction = get_mold_direction()

    classifications = classify_all_faces(
        shape,
        direction,
    )

    print()
    print(
        "Z=22 TRANSITION EDGE ANALYSIS"
    )
    print(
        "------------------------------"
    )

    print(
        f"Faces    : {face_map.Size()}"
    )

    print(
        f"Edges    : {edge_map.Size()}"
    )

    print(
        f"Vertices : {vertex_map.Size()}"
    )

    print(
        f"Mold direction : {direction}"
    )

    # -----------------------------------------------------
    # SECTION EDGES
    # -----------------------------------------------------

    print()
    print(
        "SECTION EDGES"
    )
    print(
        "-------------"
    )

    below_edges = find_section_edges(
        edge_map,
        vertex_map,
        SECTION_Z_BELOW,
    )

    above_edges = find_section_edges(
        edge_map,
        vertex_map,
        SECTION_Z_ABOVE,
    )

    exact_edges = find_section_edges(
        edge_map,
        vertex_map,
        TARGET_Z,
    )

    print(
        f"Z={SECTION_Z_BELOW:.2f} edges : "
        f"{len(below_edges)}"
    )

    print(
        f"Z={TARGET_Z:.2f} edges : "
        f"{len(exact_edges)}"
    )

    print(
        f"Z={SECTION_Z_ABOVE:.2f} edges : "
        f"{len(above_edges)}"
    )

    # -----------------------------------------------------
    # EDGES TOUCHING EXACT Z=22
    # -----------------------------------------------------

    print()
    print(
        "EDGES TOUCHING Z=22"
    )
    print(
        "-------------------"
    )

    for edge_id in exact_edges:

        edge = edge_map.FindKey(
            edge_id
        )

        z_range = edge_z_range(
            edge,
            vertex_map,
        )

        if z_range is None:
            continue

        print(
            f"Edge {edge_id:4d} : "
            f"Z {z_range[0]:.6f}"
            f" -> "
            f"{z_range[1]:.6f}"
        )

    # -----------------------------------------------------
    # TARGET TRANSITION EDGES
    # -----------------------------------------------------

    print()
    print(
        "TARGET TRANSITION EDGES"
    )
    print(
        "-----------------------"
    )

    target_edges = set()

    for edge_id, faces in edge_faces.items():

        if not faces:
            continue

        if any(
            face_id in TARGET_FACES
            for face_id in faces
        ):
            target_edges.add(edge_id)

    print(
        f"Target edges : "
        f"{len(target_edges)}"
    )

    # -----------------------------------------------------
    # DETAILED TARGET EDGE INSPECTION
    # -----------------------------------------------------

    for edge_id in sorted(
        target_edges
    ):

        print()

        print(
            "================================"
        )

        print_edge(
            edge_id,
            edge_map,
            vertex_map,
            edge_faces,
            classifications,
        )

    # -----------------------------------------------------
    # EDGES SHARED BY IMPORTANT FACES
    # -----------------------------------------------------

    print()
    print(
        "IMPORTANT FACE-TO-FACE EDGES"
    )
    print(
        "----------------------------"
    )

    important_pairs = [
        (326, 367),
        (326, 323),
        (326, 324),
        (326, 327),
        (326, 363),
        (326, 345),
        (367, 364),
        (367, 365),
        (367, 368),
        (367, 386),
        (367, 404),
        (367, 39),
        (39, 10),
        (39, 28),
        (39, 326),
        (39, 367),
        (36, 39),
    ]

    for face_a, face_b in important_pairs:

        shared = []

        for edge_id, faces in edge_faces.items():

            if (
                face_a in faces
                and face_b in faces
            ):
                shared.append(edge_id)

        if shared:

            print(
                f"Faces {face_a} / {face_b}"
            )

            print(
                f"  Shared edges : {shared}"
            )

    # -----------------------------------------------------
    # DIRECT +/- EDGES AROUND TRANSITION
    # -----------------------------------------------------

    print()
    print(
        "DIRECT + / - TRANSITION EDGES"
    )
    print(
        "-----------------------------"
    )

    direct_edges = []

    for edge_id, faces in edge_faces.items():

        if len(faces) != 2:
            continue

        a = classifications.get(
            faces[0],
            0,
        )

        b = classifications.get(
            faces[1],
            0,
        )

        if (
            a * b == -1
            and edge_id in target_edges
        ):
            direct_edges.append(
                edge_id
            )

    print(
        f"Direct + / - edges : "
        f"{len(direct_edges)}"
    )

    print(
        direct_edges
    )

    # -----------------------------------------------------
    # SUMMARY
    # -----------------------------------------------------

    print()
    print(
        "SUMMARY"
    )
    print(
        "-------"
    )

    print(
        f"Z={SECTION_Z_BELOW:.2f} section edges : "
        f"{len(below_edges)}"
    )

    print(
        f"Z={TARGET_Z:.2f} section edges : "
        f"{len(exact_edges)}"
    )

    print(
        f"Z={SECTION_Z_ABOVE:.2f} section edges : "
        f"{len(above_edges)}"
    )

    print(
        f"Target transition edges : "
        f"{len(target_edges)}"
    )

    print(
        f"Direct + / - target edges : "
        f"{len(direct_edges)}"
    )


if __name__ == "__main__":
    main()