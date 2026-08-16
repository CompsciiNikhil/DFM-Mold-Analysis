from pathlib import Path

import numpy as np
import pyvista as pv

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRepMesh import BRepMesh_IncrementalMesh
from OCC.Core.BRep import BRep_Tool

from geometry.topology import build_face_edge_adjacency
from geometry.normal_sampler import sample_face_normals

from analysis.parting_edges import (
    classify_face_normals,
    find_candidate_parting_edges,
)

from analysis.edge_chains import (
    build_edge_vertex_map,
    group_edges_by_vertices,
)

from analysis.chain_points import get_ordered_chain_points


STEP_FILE = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "Part3.stp"
)


OPTIMIZED_DIRECTION = np.array([
    -0.16639158,
    -0.09419524,
    0.98155035,
])

Z_DIRECTION = np.array([
    0.0,
    0.0,
    1.0,
])


def load_shape():

    reader = STEPControl_Reader()

    if reader.ReadFile(str(STEP_FILE)) != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()

    return reader.OneShape()


def shape_to_pyvista(shape):

    BRepMesh_IncrementalMesh(
        shape,
        0.2,
    )

    points = []
    faces = []

    point_offset = 0

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    while explorer.More():

        face = explorer.Current()

        location = face.Location()

        triangulation = BRep_Tool.Triangulation(
            face,
            location,
        )

        if triangulation is not None:

            local_start = point_offset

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

            point_offset += triangulation.NbNodes()

            for i in range(
                1,
                triangulation.NbTriangles() + 1,
            ):

                triangle = triangulation.Triangle(i)

                n1, n2, n3 = triangle.Get()

                faces.append([
                    3,
                    local_start + n1 - 1,
                    local_start + n2 - 1,
                    local_start + n3 - 1,
                ])

        explorer.Next()

    if not points or not faces:
        raise RuntimeError(
            "Could not generate triangulation."
        )

    return pv.PolyData(
        np.asarray(points),
        np.asarray(faces),
    )


def get_parting_line(shape):

    direction = OPTIMIZED_DIRECTION

    face_edges, edge_faces = build_face_edge_adjacency(
        shape
    )

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    face_classifications = {}

    face_id = 0

    while explorer.More():

        face = explorer.Current()
        face_id += 1

        normals = sample_face_normals(
            face,
            3,
            3,
        )

        face_classifications[face_id] = (
            classify_face_normals(
                normals,
                direction,
            )
        )

        explorer.Next()

    candidate_edges = find_candidate_parting_edges(
        face_edges,
        edge_faces,
        face_classifications,
    )

    edge_map, vertex_map, edge_vertices = (
        build_edge_vertex_map(shape)
    )

    chains = group_edges_by_vertices(
        candidate_edges,
        edge_vertices,
    )

    largest_chain = chains[0]

    edge_objects = [
        edge_map.FindKey(edge_id)
        for edge_id in largest_chain
    ]

    points = get_ordered_chain_points(
        edge_objects,
        vertex_map,
    )

    return points, len(candidate_edges), len(chains)


def calculate_angle(a, b):

    a = a / np.linalg.norm(a)
    b = b / np.linalg.norm(b)

    dot = np.clip(
        np.dot(a, b),
        -1.0,
        1.0,
    )

    return np.degrees(
        np.arccos(dot)
    )


def main():

    shape = load_shape()

    part_mesh = shape_to_pyvista(shape)

    points, candidate_count, chain_count = (
        get_parting_line(shape)
    )

    line_points = np.asarray(
        points,
        dtype=float,
    )

    line = pv.lines_from_points(
        line_points,
        close=True,
    )

    # ---------------------------------------------------------
    # Normalize directions
    # ---------------------------------------------------------

    optimized = (
        OPTIMIZED_DIRECTION
        / np.linalg.norm(OPTIMIZED_DIRECTION)
    )

    z_direction = (
        Z_DIRECTION
        / np.linalg.norm(Z_DIRECTION)
    )

    angle = calculate_angle(
        optimized,
        z_direction,
    )

    # ---------------------------------------------------------
    # Visualization
    # ---------------------------------------------------------

    plotter = pv.Plotter()

    plotter.add_mesh(
        part_mesh,
        opacity=0.65,
    )

    plotter.add_mesh(
        line,
        line_width=6,
    )

    center = np.asarray(
        part_mesh.center,
        dtype=float,
    )

    bounds = np.asarray(
        part_mesh.bounds,
        dtype=float,
    )

    size = np.linalg.norm([
        bounds[1] - bounds[0],
        bounds[3] - bounds[2],
        bounds[5] - bounds[4],
    ])

    arrow_scale = size * 0.30

    # Optimized direction.
    optimized_arrow = pv.Arrow(
        start=center,
        direction=optimized,
        scale=arrow_scale,
    )

    # Pure Z direction.
    z_arrow = pv.Arrow(
        start=center,
        direction=z_direction,
        scale=arrow_scale,
    )

    plotter.add_mesh(
        optimized_arrow,
        label="Optimized direction",
    )

    plotter.add_mesh(
        z_arrow,
        label="Pure Z direction",
    )

    plotter.add_legend()

    plotter.add_axes()

    print("\nDIRECTION COMPARISON")
    print("--------------------")

    print(
        "Optimized direction : "
        f"[{optimized[0]:.6f}, "
        f"{optimized[1]:.6f}, "
        f"{optimized[2]:.6f}]"
    )

    print(
        "Pure Z direction    : "
        f"[{z_direction[0]:.6f}, "
        f"{z_direction[1]:.6f}, "
        f"{z_direction[2]:.6f}]"
    )

    print(
        f"Angle from Z        : {angle:.4f} degrees"
    )

    print(
        f"Candidate edges     : {candidate_count}"
    )

    print(
        f"Connected chains    : {chain_count}"
    )

    print(
        f"Parting-line points  : {len(points)}"
    )

    plotter.show(
        title="Part3 - Mold Direction Comparison"
    )


if __name__ == "__main__":
    main()