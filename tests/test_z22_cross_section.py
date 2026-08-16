import os
import sys
import math

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Section
from OCC.Core.gp import gp_Pln, gp_Pnt, gp_Dir
from OCC.Core.TopAbs import TopAbs_EDGE, TopAbs_VERTEX
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.BRep import BRep_Tool


STEP_FILE = "data/Part3.stp"

Z_LEVELS = [
    21.5,
    21.9,
    21.99,
    22.0,
    22.01,
    22.1,
    22.5,
]


def load_shape():

    reader = STEPControl_Reader()

    if reader.ReadFile(
        STEP_FILE
    ) != IFSelect_RetDone:

        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    return reader.OneShape()


def edge_vertices(edge):

    points = []

    explorer = TopExp_Explorer(
        edge,
        TopAbs_VERTEX,
    )

    while explorer.More():

        vertex = explorer.Current()

        point = BRep_Tool.Pnt(
            vertex
        )

        points.append(
            (
                point.X(),
                point.Y(),
                point.Z(),
            )
        )

        explorer.Next()

    return points


def edge_length(edge):

    points = edge_vertices(edge)

    if len(points) < 2:
        return 0.0

    a = points[0]
    b = points[-1]

    return math.sqrt(
        (a[0] - b[0]) ** 2
        + (a[1] - b[1]) ** 2
        + (a[2] - b[2]) ** 2
    )


def section_at_z(shape, z):

    plane = gp_Pln(
        gp_Pnt(0.0, 0.0, z),
        gp_Dir(0.0, 0.0, 1.0),
    )

    section = BRepAlgoAPI_Section(
        shape,
        plane,
        False,
    )

    section.Build()

    if not section.IsDone():
        raise RuntimeError(
            f"Section failed at Z={z}"
        )

    return section.Shape()


def analyze_section(section):

    edges = []

    explorer = TopExp_Explorer(
        section,
        TopAbs_EDGE,
    )

    while explorer.More():

        edge = explorer.Current()

        edges.append(edge)

        explorer.Next()

    total_length = sum(
        edge_length(edge)
        for edge in edges
    )

    return edges, total_length


def main():

    shape = load_shape()

    print(
        "\nZ=22 CROSS-SECTION ANALYSIS"
    )

    print(
        "---------------------------"
    )

    print(
        "Testing slices around Z=22"
    )

    print(
        "\n"
    )

    print(
        "Z        Edges    Length"
    )

    print(
        "-------------------------"
    )

    results = []

    for z in Z_LEVELS:

        section = section_at_z(
            shape,
            z,
        )

        edges, length = analyze_section(
            section
        )

        results.append(
            (
                z,
                len(edges),
                length,
            )
        )

        print(
            f"{z:7.2f} "
            f"{len(edges):8d} "
            f"{length:12.6f}"
        )

    print(
        "\nDETAILED SECTIONS"
    )

    print(
        "-----------------"
    )

    for z, edge_count, length in results:

        print(
            f"\nZ = {z:.2f}"
        )

        print(
            f"Edges  : {edge_count}"
        )

        print(
            f"Length : {length:.6f}"
        )


if __name__ == "__main__":
    main()