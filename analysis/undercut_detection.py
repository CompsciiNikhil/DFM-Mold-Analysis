import numpy as np

from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
from OCC.Core.BRepIntCurveSurface import BRepIntCurveSurface_Inter
from OCC.Core.TopAbs import (
    TopAbs_EDGE,
    TopAbs_FACE,
    TopAbs_REVERSED,
)
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.gp import gp_Dir, gp_Lin, gp_Pnt, gp_Vec

def classify_undercut_confidence(blocked_ratio):
    """
    Classify geometric undercut confidence based on
    the percentage of sampled rays that are blocked.

    Returns:
        STRONG       : 100% blocked
        HIGH         : 75% to <100% blocked
        PARTIAL      : 50% to <75% blocked
        NOT_UNDERCUT : <50% blocked
    """

    blocked_ratio = float(blocked_ratio)

    if blocked_ratio >= 1.0:
        return "STRONG"

    if blocked_ratio >= 0.75:
        return "HIGH"

    if blocked_ratio >= 0.50:
        return "PARTIAL"

    return "NOT_UNDERCUT"

# =========================================================
# VECTOR UTILITIES
# =========================================================

def normalize_direction(direction):
    """
    Normalize a mold direction vector.
    """

    direction = np.asarray(
        direction,
        dtype=float,
    )

    magnitude = np.linalg.norm(direction)

    if magnitude < 1e-12:
        raise ValueError(
            "Mold direction cannot be zero."
        )

    return direction / magnitude


def point_to_array(point):
    """
    Convert OpenCASCADE point to NumPy array.
    """

    return np.array(
        [
            point.X(),
            point.Y(),
            point.Z(),
        ],
        dtype=float,
    )


def array_to_point(point):
    """
    Convert NumPy point to OpenCASCADE point.
    """

    return gp_Pnt(
        float(point[0]),
        float(point[1]),
        float(point[2]),
    )


# =========================================================
# FACE SAMPLE POINTS + NORMALS
# =========================================================

def sample_face_point_and_normal(
    face,
    samples_u=3,
    samples_v=3,
):
    """
    Sample valid points and surface normals
    across a B-Rep face.

    Returns
    -------
    list
        List of:

            (
                point,
                normal
            )

        where normal is gp_Dir.
    """

    surface = BRepAdaptor_Surface(
        face,
        True,
    )

    u_min = surface.FirstUParameter()
    u_max = surface.LastUParameter()

    v_min = surface.FirstVParameter()
    v_max = surface.LastVParameter()

    samples = []

    for i in range(samples_u):

        u = (
            u_min
            + ((i + 0.5) / samples_u)
            * (u_max - u_min)
        )

        for j in range(samples_v):

            v = (
                v_min
                + ((j + 0.5) / samples_v)
                * (v_max - v_min)
            )

            try:

                point = surface.Value(
                    u,
                    v,
                )

                du = gp_Vec()
                dv = gp_Vec()

                surface.D1(
                    u,
                    v,
                    point,
                    du,
                    dv,
                )

                normal = du.Crossed(dv)

                if normal.Magnitude() < 1e-12:
                    continue

                normal.Normalize()

                if (
                    face.Orientation()
                    == TopAbs_REVERSED
                ):
                    normal.Reverse()

                samples.append(
                    (
                        point,
                        gp_Dir(normal),
                    )
                )

            except Exception:
                continue

    return samples


# =========================================================
# MODEL FACE INVENTORY
# =========================================================

def extract_faces(shape):
    """
    Extract all model faces.
    """

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    faces = []

    while explorer.More():

        faces.append(
            explorer.Current()
        )

        explorer.Next()

    return faces


# =========================================================
# FACE IDENTITY
# =========================================================

def same_face(face_a, face_b):
    """
    Check whether two OCC faces represent
    the same topological face.
    """

    try:
        return face_a.IsSame(face_b)

    except Exception:
        return False


# =========================================================
# FACE ADJACENCY
# =========================================================

def get_face_edges(face):
    """
    Extract the topological edges belonging to a face.
    """

    explorer = TopExp_Explorer(
        face,
        TopAbs_EDGE,
    )

    edges = []

    while explorer.More():

        edges.append(
            explorer.Current()
        )

        explorer.Next()

    return edges


def faces_share_edge(
    face_a,
    face_b,
):
    """
    Determine whether two faces share a
    topological edge.

    This is important for ray casting because
    an intersection with a directly adjacent
    face can represent a boundary/touching
    condition rather than a true obstruction.
    """

    try:

        edges_a = get_face_edges(
            face_a
        )

        edges_b = get_face_edges(
            face_b
        )

        for edge_a in edges_a:

            for edge_b in edges_b:

                try:

                    if edge_a.IsSame(
                        edge_b
                    ):
                        return True

                except Exception:
                    continue

    except Exception:
        return False

    return False


def find_adjacent_faces(
    candidate_face,
    model_faces,
):
    """
    Find all model faces that share a topological
    edge with the candidate face.

    Returns
    -------
    list
        Adjacent faces.
    """

    adjacent_faces = []

    for model_face in model_faces:

        if same_face(
            model_face,
            candidate_face,
        ):
            continue

        if faces_share_edge(
            candidate_face,
            model_face,
        ):
            adjacent_faces.append(
                model_face
            )

    return adjacent_faces


# =========================================================
# OFFSET SAMPLE POINT
# =========================================================

def offset_point_from_face(
    point,
    normal,
    distance=0.01,
):
    """
    Move the ray origin slightly away from
    the candidate face.

    The offset prevents the ray from beginning
    exactly on the B-Rep surface.
    """

    p = point_to_array(
        point
    )

    n = np.array(
        [
            normal.X(),
            normal.Y(),
            normal.Z(),
        ],
        dtype=float,
    )

    magnitude = np.linalg.norm(n)

    if magnitude < 1e-12:
        return point

    n /= magnitude

    return array_to_point(
        p + n * distance
    )


# =========================================================
# RAY / FACE INTERSECTION
# =========================================================

def intersect_ray_with_face(
    origin,
    direction,
    face,
    ray_length=100.0,
):
    """
    Intersect a finite extraction ray with
    a B-Rep face.

    Returns
    -------
    list
        List of:

            (
                distance,
                intersection_point
            )
    """

    direction = normalize_direction(
        direction
    )

    ray = gp_Lin(
        origin,
        gp_Dir(
            float(direction[0]),
            float(direction[1]),
            float(direction[2]),
        ),
    )

    intersector = (
        BRepIntCurveSurface_Inter()
    )

    try:

        intersector.Init(
            face,
            ray,
            1e-7,
        )

    except Exception:
        return []

    hits = []

    while intersector.More():

        try:

            point = intersector.Pnt()

            delta = gp_Vec(
                origin,
                point,
            )

            distance = delta.Magnitude()

            if (
                distance > 1e-7
                and distance <= ray_length
            ):

                hits.append(
                    (
                        float(distance),
                        point,
                    )
                )

        except Exception:
            pass

        intersector.Next()

    hits.sort(
        key=lambda item: item[0]
    )

    return hits


# =========================================================
# FIRST MODEL INTERSECTION
# =========================================================

def find_first_model_intersection(
    origin,
    direction,
    candidate_face,
    model_faces,
    ray_length=100.0,
    ignored_faces=None,
    minimum_hit_distance=0.05,
    blocker_orientation_threshold=0.0,
):
    """
    Find the closest meaningful intersection between the
    extraction ray and another model face.

    Also evaluates the blocking face orientation relative
    to the mold direction.

    Returns:
        (
            distance,
            point,
            model_face,
            blocker_dot,
            blocker_valid
        )
    """

    if ignored_faces is None:
        ignored_faces = []

    direction = normalize_direction(direction)

    intersections = []

    for model_face in model_faces:

        # Ignore candidate face.
        if same_face(
            model_face,
            candidate_face,
        ):
            continue

        # Ignore known adjacent faces.
        is_ignored = False

        for ignored_face in ignored_faces:

            if same_face(
                model_face,
                ignored_face,
            ):
                is_ignored = True
                break

        if is_ignored:
            continue

        # Ray intersection.
        hits = intersect_ray_with_face(
            origin,
            direction,
            model_face,
            ray_length,
        )

        for distance, point in hits:

            if distance < minimum_hit_distance:
                continue

            # Analyze blocking-face orientation.
            blocker_samples = sample_face_point_and_normal(
                model_face,
                3,
                3,
            )

            blocker_dots = []

            for _, blocker_normal in blocker_samples:

                blocker_vector = np.array(
                    [
                        blocker_normal.X(),
                        blocker_normal.Y(),
                        blocker_normal.Z(),
                    ],
                    dtype=float,
                )

                magnitude = np.linalg.norm(
                    blocker_vector
                )

                if magnitude < 1e-12:
                    continue

                blocker_vector /= magnitude

                blocker_dots.append(
                    float(
                        np.dot(
                            blocker_vector,
                            direction,
                        )
                    )
                )

            if blocker_dots:
                blocker_dot = float(
                    np.mean(blocker_dots)
                )
            else:
                blocker_dot = 0.0

            blocker_valid = (
                blocker_dot
                > blocker_orientation_threshold
            )

            intersections.append(
                (
                    float(distance),
                    point,
                    model_face,
                    blocker_dot,
                    blocker_valid,
                )
            )

    if not intersections:
        return None

    intersections.sort(
        key=lambda item: item[0]
    )

    # Prefer the closest blocker whose orientation
    # is meaningful for the selected mold direction.
    valid_intersections = [
        item
        for item in intersections
        if item[4]
    ]

    if valid_intersections:

        valid_intersections.sort(
            key=lambda item: item[0]
        )

        return valid_intersections[0]

    # No orientation-valid blocker exists.
    return None


# =========================================================
# SINGLE SAMPLE ACCESSIBILITY
# =========================================================

def analyze_sample_accessibility(
    point,
    normal,
    direction,
    candidate_face,
    model_faces,
    ray_length=100.0,
    offset_distance=0.01,
    ignored_faces=None,
    minimum_hit_distance=0.05,
):
    """
    Determine whether another non-adjacent model face
    blocks the extraction direction.
    """

    origin = offset_point_from_face(
        point,
        normal,
        offset_distance,
    )

    hit = find_first_model_intersection(
        origin,
        direction,
        candidate_face,
        model_faces,
        ray_length,
        ignored_faces=ignored_faces,
        minimum_hit_distance=minimum_hit_distance,
    )

    if hit is None:

        return {
            "blocked": False,
            "first_distance": None,
            "hit_point": None,
            "hit_face": None,
            "blocker_dot": None,
            "blocker_valid": False,
        }

    (
        distance,
        hit_point,
        hit_face,
        blocker_dot,
        blocker_valid,
    ) = hit

    return {
        "blocked": True,
        "first_distance": float(
            distance
        ),
        "hit_point": hit_point,
        "hit_face": hit_face,
        "blocker_dot": float(
            blocker_dot
        ),
        "blocker_valid": bool(
            blocker_valid
        ),
    }


# =========================================================
# FACE UNDERCUT ANALYSIS V4
# =========================================================

def analyze_face_undercut(
    face,
    shape,
    direction,
    samples_u=3,
    samples_v=3,
    ray_length=100.0,
    offset_distance=0.01,
    minimum_hit_distance=0.05,
):
    """
    V4 geometric undercut analysis.

    Improvements over V3
    --------------------

    1. Uses actual B-Rep ray/face intersections.

    2. Ignores the candidate face.

    3. Ignores directly adjacent faces.

    4. Rejects extremely small numerical
       intersections.

    5. Keeps detailed obstruction information.
    """

    direction = normalize_direction(
        direction
    )

    samples = sample_face_point_and_normal(
        face,
        samples_u,
        samples_v,
    )

    if not samples:

        return {
            "sample_count": 0,
            "blocked_samples": 0,
            "clear_samples": 0,
            "blocked_ratio": 0.0,
            "accessible_ratio": 0.0,
            "geometric_undercut": False,
            "sample_results": [],
            "adjacent_face_count": 0,
            "blocker_valid_count": 0,
            "blocker_invalid_count": 0,
        }

    model_faces = extract_faces(
        shape
    )

    if not model_faces:

        return {
            "sample_count": len(samples),
            "blocked_samples": 0,
            "clear_samples": len(samples),
            "blocked_ratio": 0.0,
            "accessible_ratio": 1.0,
            "geometric_undercut": False,
            "sample_results": [],
            "adjacent_face_count": 0,
            "blocker_valid_count": 0,
            "blocker_invalid_count": 0,
        }

    # -----------------------------------------------------
    # FIND TOPOLOGICAL NEIGHBOURS ONCE
    # -----------------------------------------------------

    adjacent_faces = find_adjacent_faces(
        face,
        model_faces,
    )

    blocked = 0
    clear = 0

    blocker_valid_count = 0
    blocker_invalid_count = 0

    sample_results = []

    # -----------------------------------------------------
    # TEST EACH SAMPLE
    # -----------------------------------------------------

    for index, (
        point,
        normal,
    ) in enumerate(
        samples,
        start=1,
    ):

        result = analyze_sample_accessibility(
            point,
            normal,
            direction,
            face,
            model_faces,
            ray_length,
            offset_distance,
            ignored_faces=adjacent_faces,
            minimum_hit_distance=minimum_hit_distance,
        )

        if result["blocked"]:

            blocked += 1

            if result["blocker_valid"]:
                blocker_valid_count += 1
            else:
                blocker_invalid_count += 1

        else:

            clear += 1

        sample_results.append(
            {
                "index": index,

                "point": point,

                "normal": normal,

                "blocked": result[
                    "blocked"
                ],

                "first_distance": result[
                    "first_distance"
                ],

                "hit_point": result[
                    "hit_point"
                ],

                "hit_face": result[
                    "hit_face"
                ],

                "blocker_dot": result[
                    "blocker_dot"
                ],

                "blocker_valid": result[
                    "blocker_valid"
                ],
            }
        )

    # -----------------------------------------------------
    # RATIOS
    # -----------------------------------------------------

    total = blocked + clear

    blocked_ratio = (
        blocked / total
        if total > 0
        else 0.0
    )

    accessible_ratio = (
        clear / total
        if total > 0
        else 0.0
    )

    # -----------------------------------------------------
    # GEOMETRIC UNDERCUT DECISION
    # -----------------------------------------------------
    #
    # A single or partial ray obstruction is not sufficient
    # to establish a geometric undercut.
    #
    # Require at least 75% of the sampled face points to be
    # blocked along the extraction direction.

    UNDERCUT_BLOCKED_RATIO = 0.75

    geometric_undercut = (
        blocked_ratio >= UNDERCUT_BLOCKED_RATIO
    )

    undercut_confidence = (
        classify_undercut_confidence(
            blocked_ratio
        )
    )

    # -----------------------------------------------------
    # RETURN
    # -----------------------------------------------------

    return {
        "sample_count": total,

        "blocked_samples": blocked,

        "clear_samples": clear,

        "blocked_ratio": float(
            blocked_ratio
        ),

        "accessible_ratio": float(
            accessible_ratio
        ),

        "geometric_undercut": bool(
            geometric_undercut
        ),

        "undercut_confidence": (
            undercut_confidence
        ),

        "sample_results": sample_results,

        "adjacent_face_count": len(
            adjacent_faces
        ),

        "blocker_valid_count": blocker_valid_count,

        "blocker_invalid_count": blocker_invalid_count,
    }


# =========================================================
# CANDIDATE FILTER
# =========================================================

def should_test_for_undercut(
    face_result,
):
    """
    Only opposite-facing faces are candidates
    for geometric undercut analysis.
    """

    if not face_result:
        return False

    if (
        face_result.get(
            "sample_count",
            0,
        )
        == 0
    ):
        return False

    return bool(
        face_result.get(
            "opposite_facing",
            False,
        )
    )


# =========================================================
# HIGH-LEVEL API
# =========================================================

def evaluate_face_undercut(
    face,
    shape,
    face_result,
    direction,
    samples_u=3,
    samples_v=3,
    ray_length=100.0,
    offset_distance=0.01,
    minimum_hit_distance=0.05,
):
    """
    Run geometric undercut analysis only for
    opposite-facing candidate faces.
    """

    result = dict(
        face_result
    )

    if not should_test_for_undercut(
        face_result
    ):

        result.update(
            {
                "undercut_tested": False,

                "undercut": {
                    "sample_count": 0,
                    "blocked_samples": 0,
                    "clear_samples": 0,
                    "blocked_ratio": 0.0,
                    "accessible_ratio": 0.0,
                    "geometric_undercut": False,
                    "sample_results": [],
                    "adjacent_face_count": 0,
                },

                "geometric_undercut": False,
            }
        )

        return result

    undercut = analyze_face_undercut(
        face,
        shape,
        direction,
        samples_u=samples_u,
        samples_v=samples_v,
        ray_length=ray_length,
        offset_distance=offset_distance,
        minimum_hit_distance=minimum_hit_distance,
    )

    result["undercut_tested"] = True

    result["undercut"] = undercut

    result["geometric_undercut"] = bool(
        undercut[
            "geometric_undercut"
        ]
    )

    return result

# =========================================================
# DIRECTION-LEVEL GEOMETRIC VALIDATION
# =========================================================

def evaluate_direction_geometric(
    shape,
    direction,
    samples_u=3,
    samples_v=3,
    ray_length=100.0,
    offset_distance=0.01,
    minimum_hit_distance=0.05,
    minimum_draft=3.0,
):
    """
    Evaluate one candidate mold direction using the
    existing geometric undercut engine.

    Pipeline
    --------
    1. Analyze every face against the candidate direction.
    2. Keep only opposite-facing faces.
    3. Run B-Rep geometric undercut detection.
    4. Aggregate the results at direction level.

    Returns
    -------
    dict
        Direction-level geometric validation statistics.
    """

    if shape is None:

        raise ValueError(
            "shape cannot be None."
        )

    direction = np.asarray(
        direction,
        dtype=float,
    )

    magnitude = np.linalg.norm(
        direction
    )

    if magnitude <= 1e-12:

        raise ValueError(
            "direction cannot have zero length."
        )

    direction = (
        direction / magnitude
    )

    # -----------------------------------------------------
    # IMPORT FACE ANALYSIS
    # -----------------------------------------------------
    #
    # Imported here to avoid creating an import cycle
    # during module initialization.
    #

    from analysis.dfm_face_analysis import (
        analyze_face,
    )

    # -----------------------------------------------------
    # EXTRACT MODEL FACES
    # -----------------------------------------------------

    model_faces = extract_faces(
        shape
    )

    if not model_faces:

        return {
            "direction": direction,

            "face_count": 0,

            "opposite_face_count": 0,

            "tested_face_count": 0,

            "geometric_undercut_count": 0,

            "geometric_clear_count": 0,

            "geometric_undercut_ratio": 0.0,

            "geometric_accessibility": 1.0,

            "undercut_faces": [],
        }

    opposite_face_count = 0

    tested_face_count = 0

    geometric_undercut_count = 0

    geometric_clear_count = 0

    undercut_faces = []

    # -----------------------------------------------------
    # FACE LOOP
    # -----------------------------------------------------

    for face_id, face in enumerate(
        model_faces,
        start=1,
    ):

        face_result = analyze_face(
            face,
            direction,
            minimum_draft=minimum_draft,
            samples_u=samples_u,
            samples_v=samples_v,
        )

        # -------------------------------------------------
        # ONLY OPPOSITE-FACING FACES
        # -------------------------------------------------

        if not face_result.get(
            "opposite_facing",
            False,
        ):

            continue

        opposite_face_count += 1

        # -------------------------------------------------
        # GEOMETRIC UNDERCUT ANALYSIS
        # -------------------------------------------------

        undercut_result = evaluate_face_undercut(
            face,
            shape,
            face_result,
            direction,
            samples_u=samples_u,
            samples_v=samples_v,
            ray_length=ray_length,
            offset_distance=offset_distance,
            minimum_hit_distance=minimum_hit_distance,
        )

        tested_face_count += 1

        if undercut_result.get(
            "geometric_undercut",
            False,
        ):

            geometric_undercut_count += 1

            undercut_faces.append(
                face_id
            )

        else:

            geometric_clear_count += 1

    # -----------------------------------------------------
    # AGGREGATE METRICS
    # -----------------------------------------------------

    if tested_face_count > 0:

        geometric_undercut_ratio = (
            geometric_undercut_count
            / tested_face_count
        )

        geometric_accessibility = (
            geometric_clear_count
            / tested_face_count
        )

    else:

        geometric_undercut_ratio = 0.0

        geometric_accessibility = 1.0

    # -----------------------------------------------------
    # RETURN
    # -----------------------------------------------------

    return {
        "direction": direction,

        "face_count": len(
            model_faces
        ),

        "opposite_face_count": (
            opposite_face_count
        ),

        "tested_face_count": (
            tested_face_count
        ),

        "geometric_undercut_count": (
            geometric_undercut_count
        ),

        "geometric_clear_count": (
            geometric_clear_count
        ),

        "geometric_undercut_ratio": float(
            geometric_undercut_ratio
        ),

        "geometric_accessibility": float(
            geometric_accessibility
        ),

        "undercut_faces": (
            undercut_faces
        ),
    }