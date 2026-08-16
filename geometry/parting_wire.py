from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeWire


def build_parting_wire(edge_objects):
    """
    Build a B-Rep wire from ordered edge objects.
    """

    wire_builder = BRepBuilderAPI_MakeWire()

    for edge in edge_objects:
        wire_builder.Add(edge)

    if not wire_builder.IsDone():
        raise RuntimeError("Failed to build parting wire.")

    return wire_builder.Wire()