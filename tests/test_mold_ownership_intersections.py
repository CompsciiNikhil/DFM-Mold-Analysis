from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Common
from OCC.Core.BRepGProp import brepgprop_VolumeProperties
from OCC.Core.GProp import GProp_GProps

from analysis.mold_assembly import (
    get_model_bounds,
    get_parting_z,
    create_top_mold_shape,
    create_bottom_mold_shape,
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


def volume(shape):

    props = GProp_GProps()

    brepgprop_VolumeProperties(
        shape,
        props,
    )

    return props.Mass()


def common_volume(
    a,
    b,
):

    result = BRepAlgoAPI_Common(
        a,
        b,
    )

    if not result.IsDone():

        raise RuntimeError(
            "Boolean common operation failed."
        )

    return volume(
        result.Shape()
    )


def main():

    print()
    print(
        "MOLD OWNERSHIP INTERSECTION TEST"
    )
    print(
        "================================"
    )

    shape = load_shape()

    bounds = get_model_bounds(
        shape
    )

    parting_z = get_parting_z(
        bounds
    )

    print()
    print(
        f"Parting Z : {parting_z:.3f}"
    )

    # -----------------------------------------------------
    # RAW MOLD HALVES
    # -----------------------------------------------------

    top = create_top_mold_shape(
        shape,
        bounds,
        parting_z,
        thickness=8.0,
        margin=3.0,
    )

    bottom = create_bottom_mold_shape(
        shape,
        bounds,
        parting_z,
        thickness=8.0,
        margin=3.0,
    )

    # -----------------------------------------------------
    # X CORES
    # -----------------------------------------------------

    sliders = create_slider_candidates(
        bounds,
        parting_z=parting_z,
        clearance=1.5,
    )

    x_pos = None
    x_neg = None

    for slider in sliders:

        core = create_slider_shape(
            shape,
            slider,
            bounds,
        )

        if slider["name"] == "SLIDER_X_POS":

            x_pos = core

        elif slider["name"] == "SLIDER_X_NEG":

            x_neg = core

    # -----------------------------------------------------
    # INTERSECTIONS
    # -----------------------------------------------------

    print()
    print(
        "TOP MOLD vs X CORES"
    )
    print(
        "-------------------"
    )

    top_x_pos = common_volume(
        top,
        x_pos,
    )

    top_x_neg = common_volume(
        top,
        x_neg,
    )

    print(
        f"TOP n X+ : {top_x_pos:.3f}"
    )

    print(
        f"TOP n X- : {top_x_neg:.3f}"
    )

    print()
    print(
        "BOTTOM MOLD vs X CORES"
    )
    print(
        "----------------------"
    )

    bottom_x_pos = common_volume(
        bottom,
        x_pos,
    )

    bottom_x_neg = common_volume(
        bottom,
        x_neg,
    )

    print(
        f"BOTTOM n X+ : {bottom_x_pos:.3f}"
    )

    print(
        f"BOTTOM n X- : {bottom_x_neg:.3f}"
    )

    print()
    print(
        "X CORE CROSS-CHECK"
    )
    print(
        "------------------"
    )

    x_cross = common_volume(
        x_pos,
        x_neg,
    )

    print(
        f"X+ n X- : {x_cross:.3f}"
    )

    print()
    print(
        "INTERPRETATION"
    )
    print(
        "=============="
    )

    print(
        "The X cores should not substantially overlap"
    )

    print(
        "each other, and the mold-half/core overlap"
    )

    print(
        "will tell us exactly what must be removed"
    )

    print(
        "from the top/bottom mold ownership."
    )


if __name__ == "__main__":
    main()
