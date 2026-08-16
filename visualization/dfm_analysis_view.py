import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np
import pyvista as pv

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopAbs import TopAbs_EDGE
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRepMesh import BRepMesh_IncrementalMesh
from OCC.Core.BRep import BRep_Tool
from OCC.Core.TopTools import TopTools_IndexedMapOfShape
from OCC.Core.TopExp import topexp

from analysis.parting_boundary import (
    build_dynamic_parting_boundary,
)

from analysis.dfm_face_analysis import (
    analyze_face,
    classify_face_result,
    merge_undercut_result,
)

from analysis.undercut_detection import (
    evaluate_face_undercut,
)

from analysis.mold_direction import (
    select_mold_direction,
)

from analysis.mold_assembly import (
    build_mold_assembly,
    get_assembly_status,
)

# =========================================================
# FILES
# =========================================================

STEP_FILE = (
    PROJECT_ROOT
    / "data"
    / "Part3.stp"
)


# =========================================================
# SETTINGS
# =========================================================

MOLD_DIRECTION = np.array(
    [0.0, 0.0, 1.0],
    dtype=float,
)

MINIMUM_DRAFT = 3.0


# =========================================================
# LOAD STEP
# =========================================================

def load_shape():

    reader = STEPControl_Reader()

    status = reader.ReadFile(
        str(STEP_FILE)
    )

    if status != IFSelect_RetDone:
        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    return reader.OneShape()


# =========================================================
# TOPOLOGY MAPS
# =========================================================

def build_topology_maps(shape):

    face_map = TopTools_IndexedMapOfShape()
    edge_map = TopTools_IndexedMapOfShape()

    topexp.MapShapes(
        shape,
        TopAbs_FACE,
        face_map,
    )

    topexp.MapShapes(
        shape,
        TopAbs_EDGE,
        edge_map,
    )

    return face_map, edge_map


# =========================================================
# FACE -> PYVISTA
# =========================================================

def face_to_pyvista(face):

    BRepMesh_IncrementalMesh(
        face,
        0.05,
    )

    location = face.Location()

    triangulation = (
        BRep_Tool.Triangulation(
            face,
            location,
        )
    )

    if triangulation is None:
        return None

    points = []

    for i in range(
        1,
        triangulation.NbNodes() + 1,
    ):

        p = triangulation.Node(i)

        points.append([
            p.X(),
            p.Y(),
            p.Z(),
        ])

    cells = []

    for i in range(
        1,
        triangulation.NbTriangles() + 1,
    ):

        triangle = (
            triangulation.Triangle(i)
        )

        n1, n2, n3 = triangle.Get()

        cells.append([
            3,
            n1 - 1,
            n2 - 1,
            n3 - 1,
        ])

    if not points or not cells:
        return None

    return pv.PolyData(
        np.asarray(points),
        np.asarray(cells),
    )


# =========================================================
# BUILD CLASSIFIED FACE MESHES
# =========================================================

# =========================================================
# BUILD CLASSIFIED FACE MESHES
# =========================================================

def build_dfm_face_meshes(
    face_map,
    shape,
):
    meshes = {
        "OK": [],
        "LOW_DRAFT": [],
        "UNDERCUT": [],
        "OPPOSITE_FACING": [],
        "NEUTRAL": [],
        "UNANALYZED": [],
    }

    face_results = {}

    # -----------------------------------------------------
    # UNDERCUT ANALYSIS SETTINGS
    # -----------------------------------------------------

    SAMPLES_U = 3
    SAMPLES_V = 3
    RAY_LENGTH = 100.0

    for face_id in range(
        1,
        face_map.Size() + 1,
    ):

        face = face_map.FindKey(
            face_id
        )

        if face.IsNull():
            continue

        # -------------------------------------------------
        # BASE FACE ANALYSIS
        # -------------------------------------------------

        result = analyze_face(
            face,
            MOLD_DIRECTION,
            minimum_draft=MINIMUM_DRAFT,
            samples_u=SAMPLES_U,
            samples_v=SAMPLES_V,
        )

        # -------------------------------------------------
        # GEOMETRIC UNDERCUT ANALYSIS
        # -------------------------------------------------
        #
        # Only opposite-facing faces are candidates.
        # The geometric engine determines whether the
        # candidate is actually blocked along the mold
        # extraction direction.

        if result.get(
            "opposite_facing",
            False,
        ):

            undercut_result = evaluate_face_undercut(
                face,
                shape,
                result,
                MOLD_DIRECTION,
                samples_u=SAMPLES_U,
                samples_v=SAMPLES_V,
                ray_length=RAY_LENGTH,
            )

            result = merge_undercut_result(
                result,
                undercut_result,
            )

        # -------------------------------------------------
        # FINAL CLASSIFICATION
        # -------------------------------------------------

        classification = classify_face_result(
            result
        )

        # -------------------------------------------------
        # STORE RESULT
        # -------------------------------------------------

        face_results[
            face_id
        ] = (
            result,
            classification,
        )

        # -------------------------------------------------
        # CONVERT FACE TO PYVISTA
        # -------------------------------------------------

        mesh = face_to_pyvista(
            face
        )

        if mesh is not None:

            meshes[
                classification
            ].append(
                mesh
            )

    return (
        meshes,
        face_results,
    )

# =========================================================
# MERGE FACE MESHES
# =========================================================

def merge_meshes(mesh_list):

    if not mesh_list:
        return None

    combined = mesh_list[0].copy()

    for mesh in mesh_list[1:]:
        combined = combined.merge(
            mesh,
            merge_points=False,
        )

    return combined


# =========================================================
# OCC EDGE -> PYVISTA POINTS
# =========================================================

def edge_to_points(edge):

    from OCC.Core.BRepAdaptor import (
        BRepAdaptor_Curve,
    )

    curve = BRepAdaptor_Curve(
        edge
    )

    first = curve.FirstParameter()
    last = curve.LastParameter()

    parameters = np.linspace(
        first,
        last,
        30,
    )

    points = []

    for parameter in parameters:

        p = curve.Value(
            parameter
        )

        points.append([
            p.X(),
            p.Y(),
            p.Z(),
        ])

    return np.asarray(
        points
    )


# =========================================================
# BUILD PARTING LOOP
# =========================================================

def build_parting_loop(
    ordered_edges,
):

    combined = []

    for edge in ordered_edges:

        points = edge_to_points(
            edge
        )

        if len(points) == 0:
            continue

        if not combined:

            combined.extend(
                points.tolist()
            )

            continue

        previous = np.asarray(
            combined[-1]
        )

        first = points[0]
        last = points[-1]

        distance_first = np.linalg.norm(
            previous - first
        )

        distance_last = np.linalg.norm(
            previous - last
        )

        if distance_last < distance_first:
            points = points[::-1]

        combined.extend(
            points.tolist()
        )

    if len(combined) < 2:
        raise RuntimeError(
            "Parting loop contains insufficient geometry."
        )

    return pv.lines_from_points(
        np.asarray(combined),
        close=True,
    )


# =========================================================
# STATISTICS
# =========================================================

def print_dfm_summary(
    face_results,
):

    counts = {
        "OK": 0,
        "LOW_DRAFT": 0,
        "UNDERCUT": 0,
        "OPPOSITE_FACING": 0,
        "NEUTRAL": 0,
        "UNANALYZED": 0,
    }

    for _, classification in face_results.values():

        counts[classification] += 1

    print()
    print(
        "DFM FACE ANALYSIS"
    )
    print(
        "-----------------"
    )

    print(
        f"OK         : {counts['OK']}"
    )

    print(
        f"LOW_DRAFT  : {counts['LOW_DRAFT']}"
    )

    print(
        f"UNDERCUT   : {counts['UNDERCUT']}"
    )

    print(
        f"OPPOSITE_FACING : "
        f"{counts['OPPOSITE_FACING']}"
    )

    print(
        f"NEUTRAL    : {counts['NEUTRAL']}"
    )

    print(
        f"UNANALYZED : {counts['UNANALYZED']}"
    )

    print()

    print(
        "LOW-DRAFT FACES"
    )

    print(
        "---------------"
    )

    low_draft = []

    for face_id, (
        result,
        classification,
    ) in face_results.items():

        if classification != "LOW_DRAFT":
            continue

        draft = result["draft"]

        low_draft.append(
            (
                face_id,
                draft["mean_draft"],
            )
        )

    for face_id, draft in low_draft:

        print(
            f"Face {face_id:3d} "
            f"| Draft = {draft:.3f}°"
        )

    print()

    # =====================================================
    # ZERO-DRAFT FACES
    # =====================================================

    zero_draft_count = 0

    for face_id, (
        result,
        classification,
    ) in face_results.items():

        if classification != "NEUTRAL":
            continue

        draft = result["draft"]

        if (
            draft["mean_draft"] is not None
            and draft["mean_draft"] < 1e-6
        ):
            zero_draft_count += 1

    print(
        "ZERO-DRAFT FACES"
    )

    print(
        "----------------"
    )

    print(
        f"Count : {zero_draft_count}"
    )

    print()

    print(
        "GEOMETRIC UNDERCUTS"
    )

    print(
        "-------------------"
    )

    undercuts = [
        face_id
        for face_id, (
            _,
            classification,
        ) in face_results.items()
        if classification == "UNDERCUT"
    ]

    print(
        undercuts
    )


# =========================================================
# MAIN
# =========================================================

def main():

    # =====================================================
    # LOAD MODEL
    # =====================================================

    shape = load_shape()

    # =====================================================
    # MOLD ASSEMBLY
    # =====================================================

    mold_assembly = build_mold_assembly(
        shape,
        margin=3.0,
        mold_thickness=8.0,
        slider_length=15.0,
        slider_clearance=2.0,
    )

    assembly_status = get_assembly_status(
        mold_assembly["sliders"]
    )

    print()
    print(
        "MOLD ASSEMBLY"
    )
    print(
        "------------"
    )

    print(
        f"Model size       : "
        f"{mold_assembly['dimensions']['x']:.3f} "
        f"x "
        f"{mold_assembly['dimensions']['y']:.3f} "
        f"x "
        f"{mold_assembly['dimensions']['z']:.3f}"
    )

    print(
        f"Mold halves      : "
        f"{assembly_status['mold_halves']}"
    )

    print(
        f"Slider candidates: "
        f"{assembly_status['slider_candidates']}"
    )

    print(
        f"Assembly status  : "
        f"{assembly_status['status']}"
    )

    # =====================================================
    # AUTOMATIC MOLD DIRECTION
    # =====================================================

    direction_result = select_mold_direction(
        shape
    )

    MOLD_DIRECTION = direction_result[
        "direction"
    ]

    print()
    print(
        "AUTOMATIC MOLD DIRECTION"
    )

    print(
        "------------------------"
    )

    print(
        f"Selected direction : "
        f"{MOLD_DIRECTION}"
    )

    print(
        f"Direction score    : "
        f"{direction_result['score']:.6f}"
    )

    print()

    print(
        "GEOMETRIC VALIDATION"
    )

    print(
        "--------------------"
    )

    geometric = direction_result[
        "geometric"
    ]

    print(
        f"Opposite faces     : "
        f"{geometric['opposite_face_count']}"
    )

    print(
        f"Geometric undercuts: "
        f"{geometric['geometric_undercut_count']}"
    )

    print(
        f"Geometric clear    : "
        f"{geometric['geometric_clear_count']}"
    )

    print(
        f"Geometric ratio    : "
        f"{geometric['geometric_undercut_ratio']:.4f}"
    )

    print(
        f"Geometric access   : "
        f"{geometric['geometric_accessibility']:.4f}"
    )

    print(
        f"3x3 score          : "
        f"{direction_result['stability']['score_3x3']:.6f}"
    )

    print(
        f"5x5 score          : "
        f"{direction_result['stability']['score_5x5']:.6f}"
    )

    print(
        f"Stability diff     : "
        f"{direction_result['stability']['difference']:.6f}"
    )

    face_map, edge_map = (
        build_topology_maps(
            shape
        )
    )

    # =====================================================
    # DFM FACE ANALYSIS
    # =====================================================

    meshes, face_results = (
        build_dfm_face_meshes(
            face_map,
            shape,
        )
    )

    # =====================================================
    # DYNAMIC PARTING BOUNDARY
    # =====================================================

    result = build_dynamic_parting_boundary(
        shape,
        MOLD_DIRECTION,
    )

    if result is None:
        raise RuntimeError(
            "Parting boundary analysis returned no result."
        )

    if not result.get(
        "success",
        False,
    ):

        reason = result.get(
            "reason",
            "UNKNOWN",
        )

        raise RuntimeError(
            "Dynamic parting boundary failed: "
            f"{reason}"
        )

    # =====================================================
    # PARTING RESULT
    # =====================================================

    face_a_id = result[
        "face_a_id"
    ]

    face_b_id = result[
        "face_b_id"
    ]

    ordered_edges = result[
        "ordered_edges"
    ]

    candidate_edges = result[
        "candidate_edges"
    ]

    bridge = result[
        "bridge"
    ]

    # =====================================================
    # PARTING LOOP
    # =====================================================

    parting_loop = build_parting_loop(
        ordered_edges
    )

    # =====================================================
    # MODEL MESH
    # =====================================================

    all_face_meshes = []

    for category_meshes in meshes.values():

        all_face_meshes.extend(
            category_meshes
        )

    model_mesh = merge_meshes(
        all_face_meshes
    )

    # =====================================================
    # CAMERA / ARROW
    # =====================================================

    center = np.asarray(
        model_mesh.center,
        dtype=float,
    )

    bounds = np.asarray(
        model_mesh.bounds,
        dtype=float,
    )

    size = np.linalg.norm([
        bounds[1] - bounds[0],
        bounds[3] - bounds[2],
        bounds[5] - bounds[4],
    ])

    arrow = pv.Arrow(
        start=center,
        direction=MOLD_DIRECTION,
        scale=size * 0.30,
    )

    # =====================================================
    # PLOTTER
    # =====================================================

    plotter = pv.Plotter(
        window_size=(1500, 950)
    )

    # =====================================================
    # FACE CATEGORY COLORS
    # =====================================================

    category_style = {

        "OK": {
            "color": "lightgray",
            "opacity": 0.35,
        },

        "LOW_DRAFT": {
            "color": "orange",
            "opacity": 0.90,
        },

        "UNDERCUT": {
            "color": "red",
            "opacity": 0.95,
        },

        "OPPOSITE_FACING": {
            "color": "purple",
            "opacity": 0.85,
        },

        "NEUTRAL": {
            "color": "yellow",
            "opacity": 0.75,
        },

        "UNANALYZED": {
            "color": "gray",
            "opacity": 0.50,
        },
    }
    # =====================================================
    # MOLD ASSEMBLY ACTORS
    # =====================================================

    top_actor = plotter.add_mesh(
        mold_assembly["top_mold"],
        color="lightgreen",
        opacity=0.25,
        show_edges=True,
        label="TOP MOLD",
    )

    bottom_actor = plotter.add_mesh(
        mold_assembly["bottom_mold"],
        color="lightblue",
        opacity=0.25,
        show_edges=True,
        label="BOTTOM MOLD",
    )

    # =====================================================
    # SLIDER ACTORS
    # =====================================================

    slider_actors = {}

    slider_colors = {
        "SLIDER_X+": "red",
        "SLIDER_X-": "red",
        "SLIDER_Y+": "blue",
        "SLIDER_Y-": "blue",
    }

    for slider in mold_assembly["sliders"]:

        name = slider["name"]

        slider_mesh = (
            mold_assembly["slider_meshes"][name]
        )

        actor = plotter.add_mesh(
            slider_mesh,
            color=slider_colors.get(
                name,
                "purple",
            ),
            opacity=0.60,
            show_edges=True,
            label=name,
        )

        slider_actors[name] = actor

    # =====================================================
    # Z-AXIS CORE / FEATURE INSERT
    # =====================================================

    z_core_actor = None

    z_core_mesh = mold_assembly.get(
        "z_core_mesh"
    )

    if z_core_mesh is not None:

        z_core_actor = plotter.add_mesh(
            z_core_mesh,
            color="purple",
            opacity=0.80,
            show_edges=True,
            label="Z-AXIS CORE",
        )

    # =====================================================
    # INTERACTIVE MOLD CONTROLS
    # =====================================================

    assembly_state = {
        "top": 0.0,
        "bottom": 0.0,
        "slider": 0.0,
        "z_core": 0.0,
    }

    def update_top_mold(value):

        distance = float(value)

        top_actor.SetPosition(
            0.0,
            0.0,
            distance,
        )

        assembly_state["top"] = distance


    def update_bottom_mold(value):

        distance = float(value)

        bottom_actor.SetPosition(
            0.0,
            0.0,
            -distance,
        )

        assembly_state["bottom"] = distance


    def update_sliders(value):

        distance = float(value)

        for slider in mold_assembly["sliders"]:

            name = slider["name"]

            actor = slider_actors[name]

            direction = np.asarray(
                slider["direction"],
                dtype=float,
            )

            actor.SetPosition(
                direction[0] * distance,
                direction[1] * distance,
                direction[2] * distance,
            )

        assembly_state["slider"] = distance

    def update_z_core(value):

        if z_core_actor is None:
            return

        distance = float(value)

        # Z-axis extraction movement.
        #
        # Positive value = move upward.
        #
        # This represents the feature/core insert
        # retracting from the cavity.

        z_core_actor.SetPosition(
            0.0,
            0.0,
            distance,
        )

        assembly_state["z_core"] = distance
    
    # =====================================================
    # GUI SLIDERS
    # =====================================================

    plotter.add_slider_widget(
        update_top_mold,
        [0.0, 20.0],
        value=0.0,
        title="TOP MOLD OPEN",
        pointa=(0.03, 0.10),
        pointb=(0.30, 0.10),
    )

    plotter.add_slider_widget(
        update_bottom_mold,
        [0.0, 20.0],
        value=0.0,
        title="BOTTOM MOLD OPEN",
        pointa=(0.03, 0.17),
        pointb=(0.30, 0.17),
    )
    
    plotter.add_slider_widget(
        update_z_core,
        [0.0, 20.0],
        value=0.0,
        title="Z-CORE RETRACTION",
        pointa=(0.03, 0.31),
        pointb=(0.30, 0.31),
    )

    plotter.add_slider_widget(
        update_sliders,
        [0.0, 20.0],
        value=0.0,
        title="SLIDER RETRACTION",
        pointa=(0.03, 0.24),
        pointb=(0.30, 0.24),
    )

    # =====================================================
    # OPEN MOLD BUTTON
    # =====================================================

    def open_mold(state):

        if not state:
            return

        top_actor.SetPosition(
            0.0,
            0.0,
            12.0,
        )

        bottom_actor.SetPosition(
            0.0,
            0.0,
            -12.0,
        )

        for slider in mold_assembly["sliders"]:

            name = slider["name"]

            actor = slider_actors[name]

            direction = np.asarray(
                slider["direction"],
                dtype=float,
            )

            actor.SetPosition(
                direction[0] * 12.0,
                direction[1] * 12.0,
                direction[2] * 12.0,
            )

        plotter.render()


    plotter.add_checkbox_button_widget(
        open_mold,
        value=False,
        position=(20, 20),
        size=40,
        color_on="green",
        color_off="gray",
    )
    # =====================================================
    # ADD DFM FACE GROUPS
    # =====================================================

    for category, category_meshes in meshes.items():

        mesh = merge_meshes(
            category_meshes
        )

        if mesh is None:
            continue

        style = category_style[
            category
        ]

        plotter.add_mesh(
            mesh,
            color=style["color"],
            opacity=style["opacity"],
            show_edges=False,
            label=category,
        )

    # =====================================================
    # PARTING FACES
    # =====================================================

    face_a = face_map.FindKey(
        face_a_id
    )

    face_b = face_map.FindKey(
        face_b_id
    )

    face_a_mesh = face_to_pyvista(
        face_a
    )

    face_b_mesh = face_to_pyvista(
        face_b
    )

    if face_a_mesh is not None:

        plotter.add_mesh(
            face_a_mesh,
            color="cyan",
            opacity=1.0,
            show_edges=True,
            line_width=2,
            label=f"Parting Face {face_a_id}",
        )

    if face_b_mesh is not None:

        plotter.add_mesh(
            face_b_mesh,
            color="cyan",
            opacity=1.0,
            show_edges=True,
            line_width=2,
            label=f"Parting Face {face_b_id}",
        )

    # =====================================================
    # DYNAMIC PARTING LOOP
    # =====================================================

    plotter.add_mesh(
        parting_loop,
        color="blue",
        line_width=12,
        render_lines_as_tubes=True,
        label="Dynamic Parting Boundary",
    )

    # =====================================================
    # MOLD DIRECTION
    # =====================================================

    plotter.add_mesh(
        arrow,
        color="green",
        label="Mold Direction",
    )

    # =====================================================
    # AXES / LEGEND
    # =====================================================

    plotter.add_axes()

    plotter.add_legend(
        bcolor="white",
        face="rectangle",
    )

    # =====================================================
    # TITLE
    # =====================================================

    plotter.add_text(
        "DFM Advisor",
        position="upper_left",
        font_size=20,
        color="white",
    )

    plotter.add_text(
        "Draft + Accessibility + Parting Boundary",
        position="upper_right",
        font_size=12,
        color="white",
    )

    plotter.reset_camera()

    # =====================================================
    # CONSOLE
    # =====================================================

    print()

    print(
        "DFM ANALYSIS VISUALIZATION"
    )

    print(
        "--------------------------"
    )

    print(
        f"STEP file       : "
        f"{STEP_FILE.name}"
    )

    print(
        f"Faces           : "
        f"{face_map.Size()}"
    )

    print(
        f"Edges           : "
        f"{edge_map.Size()}"
    )

    print()

    print_dfm_summary(
        face_results
    )

    print()

    print(
        "DYNAMIC PARTING BOUNDARY"
    )

    print(
        "------------------------"
    )

    print(
        f"Face A          : "
        f"{face_a_id}"
    )

    print(
        f"Face B          : "
        f"{face_b_id}"
    )

    print(
        f"Candidate edges : "
        f"{len(candidate_edges)}"
    )

    print(
        f"Ordered edges   : "
        f"{len(ordered_edges)}"
    )

    print(
        f"Closed          : "
        f"{result.get('closed', False)}"
    )

    print(
        f"Symmetry error  : "
        f"{result.get('symmetry_error', 0.0):.6f}"
    )

    print()

    print(
        "SELECTED BRIDGE"
    )

    print(
        "---------------"
    )

    print(
        f"Pairing         : "
        f"{bridge.get('pairing', 'N/A')}"
    )

    print(
        f"Connector 1     : "
        f"{bridge.get('len1', 0.0):.6f}"
    )

    print(
        f"Connector 2     : "
        f"{bridge.get('len2', 0.0):.6f}"
    )

    print(
        f"Total connector : "
        f"{bridge.get('total_length', 0.0):.6f}"
    )

    print()

    print(
        "MOLD DIRECTION"
    )

    print(
        "--------------"
    )

    print(
        f"[{MOLD_DIRECTION[0]:.1f}, "
        f"{MOLD_DIRECTION[1]:.1f}, "
        f"{MOLD_DIRECTION[2]:.1f}]"
    )

    print()

    print(
        "FINAL RESULT"
    )

    print(
        "------------"
    )

    print(
        "STATUS : "
        "DFM FACE ANALYSIS + "
        "CLOSED PARTING LOOP"
    )

    # =====================================================
    # SHOW
    # =====================================================

    plotter.show(
        title=(
            "DFM Advisor - "
            "Face Analysis"
        )
    )


if __name__ == "__main__":
    main()