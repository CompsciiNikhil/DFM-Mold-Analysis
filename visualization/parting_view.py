import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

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


def load_shape():
    reader = STEPControl_Reader()

    if reader.ReadFile(str(STEP_FILE)) != IFSelect_RetDone:
        raise RuntimeError("STEP file could not be read.")

    reader.TransferRoots()

    return reader.OneShape()


def shape_to_pyvista(shape):
    """
    Convert the B-Rep faces into a PyVista surface.
    """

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

            # pythonOCC 7.9 uses Node(i), not Nodes().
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
            "Could not generate triangulation for STEP shape."
        )

    mesh = pv.PolyData(
        np.asarray(points),
        np.asarray(faces),
    )

    return mesh


def main():

    shape = load_shape()

    direction = np.array([
        -0.1664,
        -0.0942,
        0.9816,
    ])

    # ---------------------------------------------------------
    # Build topology
    # ---------------------------------------------------------

    face_edges, edge_faces = build_face_edge_adjacency(
        shape
    )

    # ---------------------------------------------------------
    # Classify faces
    # ---------------------------------------------------------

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

    # ---------------------------------------------------------
    # Find candidate parting edges
    # ---------------------------------------------------------

    candidate_edges = find_candidate_parting_edges(
        face_edges,
        edge_faces,
        face_classifications,
    )

    # ---------------------------------------------------------
    # Build connected chains
    # ---------------------------------------------------------

    edge_map, vertex_map, edge_vertices = (
        build_edge_vertex_map(shape)
    )

    chains = group_edges_by_vertices(
        candidate_edges,
        edge_vertices,
    )

    if not chains:
        raise RuntimeError(
            "No candidate parting chains found."
        )

    largest_chain = chains[0]

    edge_objects = [
        edge_map.FindKey(edge_id)
        for edge_id in largest_chain
    ]

    # ---------------------------------------------------------
    # Get ordered parting-line points
    # ---------------------------------------------------------

    points = get_ordered_chain_points(
        edge_objects,
        vertex_map,
    )

    if len(points) < 3:
        raise RuntimeError(
            "Parting chain contains insufficient points."
        )

    # ---------------------------------------------------------
    # Convert CAD part to PyVista
    # ---------------------------------------------------------

    part_mesh = shape_to_pyvista(shape)

    # ---------------------------------------------------------
    # Create visualization
    # ---------------------------------------------------------

    plotter = pv.Plotter()

    plotter.add_mesh(
        part_mesh,
        show_edges=False,
        opacity=0.65,
    )

    # Parting line.
    line_points = np.asarray(
        points,
        dtype=float,
    )

    line = pv.lines_from_points(
        line_points,
        close=True,
    )

    plotter.add_mesh(
        line,
        line_width=6,
    )

    # ---------------------------------------------------------
    # Mold direction arrow
    # ---------------------------------------------------------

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

    arrow = pv.Arrow(
        start=center,
        direction=direction,
        scale=size * 0.25,
    )

    plotter.add_mesh(
        arrow,
    )

    plotter.add_axes()

    print("\nPARTING LINE VISUALIZATION")
    print("--------------------------")
    print(f"Candidate edges : {len(candidate_edges)}")
    print(f"Chains          : {len(chains)}")
    print(f"Selected edges  : {len(largest_chain)}")
    print(f"Line points     : {len(points)}")
    print(f"Direction       : {direction}")

    plotter.show(
        title="Part3 - Parting Line Candidate"
    )


if __name__ == "__main__":
    main()