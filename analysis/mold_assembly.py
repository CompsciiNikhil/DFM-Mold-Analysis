import numpy as np
import pyvista as pv

from OCC.Core.Bnd import Bnd_Box
from OCC.Core.BRepBndLib import brepbndlib
from OCC.Core.BRepMesh import BRepMesh_IncrementalMesh
from OCC.Core.BRep import BRep_Tool
from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCC.Core.gp import gp_Pnt, gp_Trsf, gp_Vec
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRepPrimAPI import (
    BRepPrimAPI_MakeBox,
    BRepPrimAPI_MakeCylinder,
    BRepPrimAPI_MakeCone,
    BRepPrimAPI_MakePrism,
)

# =========================================================
# CONFIGURATION
# =========================================================

DEFAULT_MOLD_MARGIN = 3.0
DEFAULT_MOLD_THICKNESS = 8.0

DEFAULT_SLIDER_CLEARANCE = 1.5

# Actual oriented slider dimensions are determined from
# the undercut envelopes.
DEFAULT_SLIDER_EXTRA_LENGTH = 8.0
DEFAULT_SLIDER_EXTRA_WIDTH = 4.0
DEFAULT_SLIDER_EXTRA_HEIGHT = 4.0

DEFAULT_PARTING_RATIO = 0.50


# =========================================================
# VECTOR UTILITIES
# =========================================================

def normalize(vector):

    vector = np.asarray(
        vector,
        dtype=float,
    )

    magnitude = np.linalg.norm(
        vector
    )

    if magnitude <= 1e-12:
        raise ValueError(
            "Vector cannot have zero length."
        )

    return vector / magnitude


def perpendicular_xy(direction):

    direction = normalize(direction)

    # 90-degree perpendicular in XY plane.
    result = np.array([
        -direction[1],
        direction[0],
        0.0,
    ])

    return normalize(result)


# =========================================================
# MODEL BOUNDS
# =========================================================

def get_model_bounds(shape):

    if shape is None:
        raise ValueError(
            "shape cannot be None."
        )

    box = Bnd_Box()

    brepbndlib.Add(
        shape,
        box,
    )

    xmin, ymin, zmin, xmax, ymax, zmax = (
        box.Get()
    )

    return {
        "xmin": float(xmin),
        "xmax": float(xmax),
        "ymin": float(ymin),
        "ymax": float(ymax),
        "zmin": float(zmin),
        "zmax": float(zmax),
    }


# =========================================================
# MODEL DIMENSIONS
# =========================================================

def get_model_dimensions(bounds):

    return {
        "x": (
            bounds["xmax"]
            - bounds["xmin"]
        ),

        "y": (
            bounds["ymax"]
            - bounds["ymin"]
        ),

        "z": (
            bounds["zmax"]
            - bounds["zmin"]
        ),
    }


# =========================================================
# PARTING LEVEL
# =========================================================

def get_parting_z(
    bounds,
    ratio=DEFAULT_PARTING_RATIO,
):

    ratio = float(
        np.clip(
            ratio,
            0.05,
            0.95,
        )
    )

    return (
        bounds["zmin"]
        + (
            bounds["zmax"]
            - bounds["zmin"]
        )
        * ratio
    )


# =========================================================
# OCC BOX
# =========================================================

def create_occ_box(
    xmin,
    xmax,
    ymin,
    ymax,
    zmin,
    zmax,
):

    dx = xmax - xmin
    dy = ymax - ymin
    dz = zmax - zmin

    if (
        dx <= 0
        or dy <= 0
        or dz <= 0
    ):
        raise ValueError(
            "Invalid box dimensions."
        )

    return BRepPrimAPI_MakeBox(
        gp_Pnt(
            xmin,
            ymin,
            zmin,
        ),
        dx,
        dy,
        dz,
    ).Shape()


# =========================================================
# BOOLEAN CUT
# =========================================================

def cut_shape(
    base,
    tool,
):

    result = BRepAlgoAPI_Cut(
        base,
        tool,
    )

    if not result.IsDone():

        raise RuntimeError(
            "Boolean mold cavity cut failed."
        )

    return result.Shape()


# =========================================================
# OCC SHAPE -> PYVISTA
# =========================================================

def occ_shape_to_pyvista(
    shape,
    deflection=0.15,
):

    if (
        shape is None
        or shape.IsNull()
    ):
        return None

    BRepMesh_IncrementalMesh(
        shape,
        deflection,
    )

    points = []
    cells = []

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    point_offset = 0

    while explorer.More():

        face = explorer.Current()

        location = face.Location()

        triangulation = (
            BRep_Tool.Triangulation(
                face,
                location,
            )
        )

        if triangulation is not None:

            local_points = []

            for i in range(
                1,
                triangulation.NbNodes() + 1,
            ):

                p = triangulation.Node(i)

                local_points.append([
                    p.X(),
                    p.Y(),
                    p.Z(),
                ])

            for p in local_points:
                points.append(p)

            for i in range(
                1,
                triangulation.NbTriangles() + 1,
            ):

                triangle = (
                    triangulation.Triangle(i)
                )

                n1, n2, n3 = (
                    triangle.Get()
                )

                cells.append([
                    3,
                    point_offset + n1 - 1,
                    point_offset + n2 - 1,
                    point_offset + n3 - 1,
                ])

            point_offset += len(
                local_points
            )

        explorer.Next()

    if (
        not points
        or not cells
    ):
        return None

    return pv.PolyData(
        np.asarray(
            points,
            dtype=float,
        ),
        np.asarray(
            cells,
            dtype=np.int64,
        ),
    )


# =========================================================
# MOLD ENVELOPE
# =========================================================

def create_mold_envelope(
    bounds,
    margin=DEFAULT_MOLD_MARGIN,
):

    return {
        "xmin":
            bounds["xmin"] - margin,

        "xmax":
            bounds["xmax"] + margin,

        "ymin":
            bounds["ymin"] - margin,

        "ymax":
            bounds["ymax"] + margin,

        "zmin":
            bounds["zmin"],

        "zmax":
            bounds["zmax"],
    }


# =========================================================
# TOP MOLD
# =========================================================

def create_top_mold_shape(
    shape,
    bounds,
    parting_z,
    thickness=DEFAULT_MOLD_THICKNESS,
    margin=DEFAULT_MOLD_MARGIN,
):

    xmin = bounds["xmin"] - margin
    xmax = bounds["xmax"] + margin

    ymin = bounds["ymin"] - margin
    ymax = bounds["ymax"] + margin

    zmin = parting_z
    zmax = bounds["zmax"] + thickness

    mold_block = create_occ_box(
        xmin,
        xmax,
        ymin,
        ymax,
        zmin,
        zmax,
    )

    return cut_shape(
        mold_block,
        shape,
    )


def create_top_mold(
    shape,
    bounds,
    parting_z=None,
    thickness=DEFAULT_MOLD_THICKNESS,
    margin=DEFAULT_MOLD_MARGIN,
):

    if parting_z is None:
        parting_z = get_parting_z(
            bounds
        )

    mold_shape = create_top_mold_shape(
        shape,
        bounds,
        parting_z,
        thickness=thickness,
        margin=margin,
    )

    return occ_shape_to_pyvista(
        mold_shape
    )


# =========================================================
# BOTTOM MOLD
# =========================================================

def create_bottom_mold_shape(
    shape,
    bounds,
    parting_z,
    thickness=DEFAULT_MOLD_THICKNESS,
    margin=DEFAULT_MOLD_MARGIN,
):

    xmin = bounds["xmin"] - margin
    xmax = bounds["xmax"] + margin

    ymin = bounds["ymin"] - margin
    ymax = bounds["ymax"] + margin

    zmin = bounds["zmin"] - thickness
    zmax = parting_z

    mold_block = create_occ_box(
        xmin,
        xmax,
        ymin,
        ymax,
        zmin,
        zmax,
    )

    return cut_shape(
        mold_block,
        shape,
    )


def create_bottom_mold(
    shape,
    bounds,
    parting_z=None,
    thickness=DEFAULT_MOLD_THICKNESS,
    margin=DEFAULT_MOLD_MARGIN,
):

    if parting_z is None:
        parting_z = get_parting_z(
            bounds
        )

    mold_shape = create_bottom_mold_shape(
        shape,
        bounds,
        parting_z,
        thickness=thickness,
        margin=margin,
    )

    return occ_shape_to_pyvista(
        mold_shape
    )


# =========================================================
# ORIENTED SLIDER DEFINITION
# =========================================================

def create_slider_definition(
    name,
    direction,
    center,
    u_span,
    v_span,
    z_span,
    parting_z,
    clearance=DEFAULT_SLIDER_CLEARANCE,
):

    direction = normalize(
        direction
    )

    u_axis = direction

    v_axis = perpendicular_xy(
        direction
    )

    center = np.asarray(
        center,
        dtype=float,
    )

    return {

        "name": name,

        "direction": direction,

        "u_axis": u_axis,

        "v_axis": v_axis,

        "center": center,

        "u_span": float(
            u_span
        ),

        "v_span": float(
            v_span
        ),

        "z_span": float(
            z_span
        ),

        "clearance": float(
            clearance
        ),

        "parting_z": float(
            parting_z
        ),
    }


# =========================================================
# ACTUAL MEASURED SLIDER DEFINITIONS
# =========================================================
#
# These values come from the oriented undercut-envelope
# analysis already performed on Part3.stp.
#
# They are NOT arbitrary X/Y boxes.
# =========================================================

def create_slider_candidates(
    bounds,
    parting_z=None,
    clearance=DEFAULT_SLIDER_CLEARANCE,
):

    if parting_z is None:

        parting_z = get_parting_z(
            bounds
        )

    # =====================================================
    # TWO-SLIDER ARCHITECTURE
    # =====================================================
    #
    # Y+ / Y- were tested against the X undercut
    # envelopes and are already covered by the X+
    # and X- feature regions.
    #
    # Therefore they do not receive independent
    # slider mechanisms.
    #
    # The remaining lateral mechanisms are:
    #
    #       X-  <---- PART ---->  X+
    #
    # =====================================================

    return [

        # -------------------------------------------------
        # X POSITIVE
        # -------------------------------------------------

        create_slider_definition(

            name="SLIDER_X_POS",

            direction=[
                0.8701,
                0.4929,
                0.0,
            ],

            center=[
                2.480,
                1.560,
                18.500,
            ],

            u_span=20.029,
            v_span=21.618,
            z_span=7.000,

            parting_z=parting_z,

            clearance=clearance,
        ),

        # -------------------------------------------------
        # X NEGATIVE
        # -------------------------------------------------

        create_slider_definition(

            name="SLIDER_X_NEG",

            direction=[
                -0.8701,
                -0.4929,
                0.0,
            ],

            center=[
                -2.480,
                -1.560,
                18.500,
            ],

            u_span=20.029,
            v_span=21.618,
            z_span=7.000,

            parting_z=parting_z,

            clearance=clearance,
        ),
    ]


# =========================================================
# ORIENTED OCC BOX
# =========================================================

def create_oriented_box(
    center,
    u_axis,
    v_axis,
    w_axis,
    u_length,
    v_length,
    w_length,
):

    u_axis = normalize(
        u_axis
    )

    v_axis = normalize(
        v_axis
    )

    w_axis = normalize(
        w_axis
    )

    center = np.asarray(
        center,
        dtype=float,
    )

    origin = (
        center
        - u_axis * u_length / 2.0
        - v_axis * v_length / 2.0
        - w_axis * w_length / 2.0
    )

    box = BRepPrimAPI_MakeBox(
        gp_Pnt(
            0.0,
            0.0,
            0.0,
        ),
        u_length,
        v_length,
        w_length,
    ).Shape()

    transform = gp_Trsf()

    transform.SetValues(
        u_axis[0],
        v_axis[0],
        w_axis[0],
        origin[0],

        u_axis[1],
        v_axis[1],
        w_axis[1],
        origin[1],

        u_axis[2],
        v_axis[2],
        w_axis[2],
        origin[2],
    )

    transformed = BRepBuilderAPI_Transform(
        box,
        transform,
        True,
    )

    transformed.Build()

    if not transformed.IsDone():

        raise RuntimeError(
            "Unable to construct oriented slider."
        )

    return transformed.Shape()


# =========================================================
# ACTUAL ORIENTED SLIDER SOLID
# =========================================================
# =========================================================
# FEATURE-BASED X SLIDER SOLID
# =========================================================

X_POS_FEATURE_FACES = [
    28, 30, 31, 33,
    353, 354, 355,
    361, 362, 363,
    395, 403,
    394, 396, 402, 404,
]

X_NEG_FEATURE_FACES = [
    10, 12, 13, 15,
    336, 344,
    376, 377, 378,
    384, 385, 386,
    335, 337, 343, 345,
]


def get_slider_feature_faces(
    shape,
    slider_name,
):
    """
    Return the actual CAD faces that form the
    lateral undercut region for this slider.

    Y undercuts are intentionally merged into
    their corresponding X slider.
    """

    if slider_name == "SLIDER_X_POS":

        target_ids = X_POS_FEATURE_FACES

    elif slider_name == "SLIDER_X_NEG":

        target_ids = X_NEG_FEATURE_FACES

    else:

        raise ValueError(
            f"Unsupported slider: {slider_name}"
        )

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    faces = []

    face_id = 1

    target_set = set(
        target_ids
    )

    while explorer.More():

        if face_id in target_set:

            faces.append(
                explorer.Current()
            )

        explorer.Next()

        face_id += 1

    return faces


def create_feature_prism(
    face,
    direction,
    length,
):
    """
    Extrude an actual CAD face along the
    slider extraction direction.

    The resulting solid represents the
    feature-forming portion of the side core.
    """

    direction = normalize(
        direction
    )

    vector = gp_Vec(
        float(direction[0] * length),
        float(direction[1] * length),
        float(direction[2] * length),
    )

    prism = BRepPrimAPI_MakePrism(
        face,
        vector,
        True,
    )

    if not prism.IsDone():

        raise RuntimeError(
            "Unable to create slider feature prism."
        )

    return prism.Shape()


def fuse_shapes(
    base,
    tool,
):
    """
    Boolean fuse with validation.
    """

    result = BRepAlgoAPI_Fuse(
        base,
        tool,
    )

    if not result.IsDone():

        raise RuntimeError(
            "Slider feature fusion failed."
        )

    return result.Shape()


def create_slider_shape(
    shape,
    slider,
    bounds=None,
):
    """
    Build a feature-driven lateral slider.

    Unlike the previous implementation, this does
    NOT construct a large box and subtract the entire
    part.

    Instead, the actual undercut faces are extruded
    along the slider extraction direction.

    Architecture:

        X+ faces + Y+ faces
                    ↓
              X+ side core

        X- faces + Y- faces
                    ↓
              X- side core
    """

    direction = normalize(
        slider["direction"]
    )

    slider_name = slider[
        "name"
    ]

    faces = get_slider_feature_faces(
        shape,
        slider_name,
    )

    if not faces:

        raise RuntimeError(
            f"No feature faces found for "
            f"{slider_name}."
        )

    # -----------------------------------------------------
    # FEATURE DEPTH
    # -----------------------------------------------------
    #
    # This is the amount by which the actual feature
    # surfaces are carried outward into the side core.
    #
    # It is deliberately independent from the old
    # envelope dimensions.
    # -----------------------------------------------------

    feature_depth = (
        8.0
        + slider["clearance"]
    )

    feature_solids = []

    for face in faces:

        try:

            prism = create_feature_prism(
                face,
                direction,
                feature_depth,
            )

            feature_solids.append(
                prism
            )

        except Exception:

            # A problematic individual face should not
            # destroy the complete slider. The remaining
            # feature faces still define the core.
            continue

    if not feature_solids:

        raise RuntimeError(
            f"Could not generate feature geometry "
            f"for {slider_name}."
        )

    # -----------------------------------------------------
    # FUSE FEATURE SOLIDS
    # -----------------------------------------------------

    slider_shape = feature_solids[0]

    for feature in feature_solids[1:]:

        slider_shape = fuse_shapes(
            slider_shape,
            feature,
        )

    # -----------------------------------------------------
    # SMALL OUTER CARRIER
    # -----------------------------------------------------
    #
    # The carrier gives the feature insert physical
    # backing material while keeping the working region
    # determined by the actual CAD faces.
    # -----------------------------------------------------

    center = np.asarray(
        slider["center"],
        dtype=float,
    )

    carrier_center = (
        center
        + direction * (
            feature_depth * 0.5
        )
    )

    carrier_length = (
        feature_depth
        + 6.0
    )

    carrier_width = (
        slider["v_span"]
        + 4.0
    )

    carrier_height = (
        slider["z_span"]
        + 4.0
    )

    carrier = create_oriented_box(
        center=carrier_center,

        u_axis=direction,

        v_axis=slider["v_axis"],

        w_axis=np.array([
            0.0,
            0.0,
            1.0,
        ]),

        u_length=carrier_length,

        v_length=carrier_width,

        w_length=carrier_height,
    )

    # -----------------------------------------------------
    # FUSE FEATURE + CARRIER
    # -----------------------------------------------------

    slider_shape = fuse_shapes(
        carrier,
        slider_shape,
    )

    # -----------------------------------------------------
    # REMOVE PART MATERIAL
    # -----------------------------------------------------
    #
    # The slider must never contain the physical part.
    # -----------------------------------------------------

    slider_shape = cut_shape(
        slider_shape,
        shape,
    )

    return slider_shape


# =========================================================
# SLIDER MESH
# =========================================================

def create_slider_mesh(
    shape,
    slider,
    bounds,
):

    slider_shape = create_slider_shape(
        shape,
        slider,
        bounds,
    )

    return occ_shape_to_pyvista(
        slider_shape
    )

# =========================================================
# Z-AXIS CORE / INSERT
# =========================================================

def create_z_core_shape(
    shape,
    bounds,
    clearance=DEFAULT_SLIDER_CLEARANCE,
):
    """
    Create the central Z-axis core/insert.

    Part3 contains Z-oriented conical geometry:
        Face 321:
            apex  = (0, 0, +7)
            axis  = -Z
            angle = 45 deg

        Face 322:
            apex  = (0, 0, -17)
            axis  = +Z
            angle = 45 deg

    The actual part is used as the cutting tool so that
    the core receives the real feature geometry rather
    than being represented by a generic block.
    """

    xmin = bounds["xmin"]
    xmax = bounds["xmax"]

    ymin = bounds["ymin"]
    ymax = bounds["ymax"]

    zmin = bounds["zmin"]
    zmax = bounds["zmax"]

    center_x = (
        xmin + xmax
    ) / 2.0

    center_y = (
        ymin + ymax
    ) / 2.0

    # -----------------------------------------------------
    # CORE CARRIER
    # -----------------------------------------------------

    core_radius = min(
        xmax - xmin,
        ymax - ymin,
    ) * 0.18

    core_radius = max(
        core_radius,
        6.0,
    )

    core_zmin = (
        zmin - clearance
    )

    core_zmax = (
        zmax + clearance
    )

    core_height = (
        core_zmax
        - core_zmin
    )

    core = BRepPrimAPI_MakeCylinder(
        core_radius,
        core_height,
    ).Shape()

    core_transform = gp_Trsf()

    core_transform.SetTranslation(
        gp_Pnt(
            0.0,
            0.0,
            0.0,
        ),
        gp_Pnt(
            center_x,
            center_y,
            core_zmin,
        ),
    )

    core = BRepBuilderAPI_Transform(
        core,
        core_transform,
        True,
    ).Shape()

    # -----------------------------------------------------
    # CUT THE PART GEOMETRY
    # -----------------------------------------------------
    #
    # This gives the core the actual negative geometry
    # corresponding to the central portion of Part3.
    #

    core = cut_shape(
        core,
        shape,
    )

    return core


def create_z_core_mesh(
    shape,
    bounds,
    clearance=DEFAULT_SLIDER_CLEARANCE,
):
    """
    Convert the Z-axis core into a PyVista mesh.
    """

    core_shape = create_z_core_shape(
        shape,
        bounds,
        clearance=clearance,
    )

    return occ_shape_to_pyvista(
        core_shape
    )


# =========================================================
# MOVE Z CORE
# =========================================================

def move_z_core(
    core_mesh,
    distance,
    direction=(0.0, 0.0, 1.0),
):
    """
    Translate the central core along its Z extraction axis.
    """

    direction = normalize(
        direction
    )

    return translate_mesh(
        core_mesh,
        direction * distance,
    )
# =========================================================
# COMPLETE MOLD ASSEMBLY
# =========================================================

def build_mold_assembly(
    shape,
    margin=DEFAULT_MOLD_MARGIN,
    mold_thickness=DEFAULT_MOLD_THICKNESS,
    slider_length=None,
    slider_clearance=DEFAULT_SLIDER_CLEARANCE,
    slider_depth=None,
    slider_height=None,
    parting_ratio=DEFAULT_PARTING_RATIO,
):

    if shape is None:

        raise ValueError(
            "shape cannot be None."
        )

    bounds = get_model_bounds(
        shape
    )

    dimensions = get_model_dimensions(
        bounds
    )

    parting_z = get_parting_z(
        bounds,
        parting_ratio,
    )

    # -----------------------------------------------------
    # RAW TOP MOLD
    # -----------------------------------------------------

    top_mold_shape = create_top_mold_shape(
        shape,
        bounds,
        parting_z,
        thickness=mold_thickness,
        margin=margin,
    )

    # -----------------------------------------------------
    # RAW BOTTOM MOLD
    # -----------------------------------------------------

    bottom_mold_shape = create_bottom_mold_shape(
        shape,
        bounds,
        parting_z,
        thickness=mold_thickness,
        margin=margin,
    )

    # -----------------------------------------------------
    # X SIDE CORES
    # -----------------------------------------------------

    sliders = create_slider_candidates(
        bounds,
        parting_z=parting_z,
        clearance=slider_clearance,
    )

    slider_shapes = {}

    slider_meshes = {}

    for slider in sliders:

        slider_shape = create_slider_shape(
            shape,
            slider,
            bounds,
        )

        slider_shapes[
            slider["name"]
        ] = slider_shape

        slider_meshes[
            slider["name"]
        ] = occ_shape_to_pyvista(
            slider_shape
        )

    # -----------------------------------------------------
    # RESERVE X-CORE OWNERSHIP
    # -----------------------------------------------------

    for slider_shape in slider_shapes.values():

        top_mold_shape = cut_shape(
            top_mold_shape,
            slider_shape,
        )

        bottom_mold_shape = cut_shape(
            bottom_mold_shape,
            slider_shape,
        )

    # -----------------------------------------------------
    # FINAL MOLD HALF MESHES
    # -----------------------------------------------------

    top_mold = occ_shape_to_pyvista(
        top_mold_shape
    )

    bottom_mold = occ_shape_to_pyvista(
        bottom_mold_shape
    )

    # -----------------------------------------------------
    # Z-AXIS CORE
    # -----------------------------------------------------

    z_core_shape = create_z_core_shape(
        shape,
        bounds,
        clearance=slider_clearance,
    )

    z_core_mesh = occ_shape_to_pyvista(
        z_core_shape
    )

    # -----------------------------------------------------
    # ASSEMBLY RESULT
    # -----------------------------------------------------

    return {
        "bounds": bounds,

        "dimensions": dimensions,

        "parting_z": float(
            parting_z
        ),

        "top_mold": top_mold,

        "bottom_mold": bottom_mold,

        "sliders": sliders,

        "slider_meshes": slider_meshes,

        "z_core_shape": z_core_shape,

        "z_core_mesh": z_core_mesh,

        "z_core_axis": np.array(
            [0.0, 0.0, 1.0],
            dtype=float,
        ),

        "z_core_status": (
            "Z_AXIS_CORE_GENERATED"
        ),
    }

# =========================================================
# TRANSLATION
# =========================================================

def translate_mesh(
    mesh,
    vector,
):

    if mesh is None:
        return None

    vector = np.asarray(
        vector,
        dtype=float,
    )

    translated = mesh.copy()

    translated.translate(
        vector,
        inplace=True,
    )

    return translated


# =========================================================
# MOVE TOP MOLD
# =========================================================

def move_top_mold(
    mold_mesh,
    distance,
    direction=(0.0, 0.0, 1.0),
):

    direction = normalize(
        direction
    )

    return translate_mesh(
        mold_mesh,
        direction * distance,
    )


# =========================================================
# MOVE BOTTOM MOLD
# =========================================================

def move_bottom_mold(
    mold_mesh,
    distance,
    direction=(0.0, 0.0, -1.0),
):

    direction = normalize(
        direction
    )

    return translate_mesh(
        mold_mesh,
        direction * distance,
    )


# =========================================================
# MOVE SLIDER
# =========================================================

def move_slider(
    slider_mesh,
    slider,
    distance,
):

    direction = normalize(
        slider["direction"]
    )

    return translate_mesh(
        slider_mesh,
        direction * distance,
    )


# =========================================================
# ASSEMBLY STATUS
# =========================================================

def get_assembly_status(
    sliders,
):

    return {

        "mold_halves": 2,

        "slider_candidates": len(
            sliders
        ),

        "slider_assisted": (
            len(sliders) > 0
        ),

        "status": (
            "ACTUAL CAVITY MOLD GENERATED"
            if sliders
            else "MOLD GENERATED"
        ),
    }