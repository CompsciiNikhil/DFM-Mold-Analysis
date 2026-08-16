from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.BRepGProp import brepgprop_VolumeProperties
from OCC.Core.GProp import GProp_GProps
from OCC.Core.Bnd import Bnd_Box
from OCC.Core.BRepBndLib import brepbndlib


from analysis.mold_assembly import (
    get_model_bounds,
    create_slider_candidates,
    create_slider_shape,
)


STEP_FILE = PROJECT_ROOT / "data" / "Part3.stp"


def load_shape():

    reader = STEPControl_Reader()

    if reader.ReadFile(
        str(STEP_FILE)
    ) != IFSelect_RetDone:

        raise RuntimeError(
            "STEP file could not be read."
        )

    reader.TransferRoots()

    return reader.OneShape()


def shape_bounds(shape):

    box = Bnd_Box()

    brepbndlib.Add(
        shape,
        box,
    )

    xmin, ymin, zmin, xmax, ymax, zmax = (
        box.Get()
    )

    return (
        xmin,
        ymin,
        zmin,
        xmax,
        ymax,
        zmax,
    )


def shape_volume(shape):

    props = GProp_GProps()

    brepgprop_VolumeProperties(
        shape,
        props,
    )

    return props.Mass()


def print_shape_info(
    name,
    shape,
):

    bounds = shape_bounds(
        shape
    )

    volume = shape_volume(
        shape
    )

    print()
    print(name)
    print("-" * len(name))

    print(
        "Bounds : "
        f"[{bounds[0]:.3f}, "
        f"{bounds[1]:.3f}, "
        f"{bounds[2]:.3f}] -> "
        f"[{bounds[3]:.3f}, "
        f"{bounds[4]:.3f}, "
        f"{bounds[5]:.3f}]"
    )

    print(
        "Span   : "
        f"{bounds[3] - bounds[0]:.3f} x "
        f"{bounds[4] - bounds[1]:.3f} x "
        f"{bounds[5] - bounds[2]:.3f}"
    )

    print(
        f"Volume : {volume:.3f}"
    )

    print(
        "Null   :",
        shape.IsNull()
    )


def main():

    print()
    print(
        "X CORE SOLID DIAGNOSTIC"
    )
    print(
        "======================="
    )

    shape = load_shape()

    model_bounds = get_model_bounds(
        shape
    )

    sliders = create_slider_candidates(
        model_bounds,
        clearance=1.5,
    )

    print()
    print(
        "MODEL BOUNDS"
    )
    print(
        "------------"
    )

    print(
        model_bounds
    )

    for slider in sliders:

        name = slider["name"]

        print()
        print(
            f"BUILDING {name}"
        )
        print(
            "-" * (
                8 + len(name)
            )
        )

        print(
            "Direction :",
            slider["direction"]
        )

        print(
            "Center    :",
            slider["center"]
        )

        print(
            "Envelope  :",
            slider["u_span"],
            "x",
            slider["v_span"],
            "x",
            slider["z_span"],
        )

        core = create_slider_shape(
            shape,
            slider,
            model_bounds,
        )

        print_shape_info(
            name + " CORE",
            core,
        )

    print()
    print(
        "RESULT"
    )
    print(
        "======"
    )

    print(
        "Both X side-core solids were constructed."
    )

    print(
        "The next stage is to test their ownership"
    )

    print(
        "against the top/bottom mold cavity."
    )


if __name__ == "__main__":
    main()
