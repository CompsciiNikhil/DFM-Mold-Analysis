from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
from OCC.Core.TopAbs import TopAbs_REVERSED
from OCC.Core.gp import gp_Vec


def sample_face_normals(face, samples_u=3, samples_v=3):
    """
    Sample local surface normals across a B-Rep face.

    Returns:
        list of (u, v, normal)
    """

    surface = BRepAdaptor_Surface(face, True)

    u_min = surface.FirstUParameter()
    u_max = surface.LastUParameter()
    v_min = surface.FirstVParameter()
    v_max = surface.LastVParameter()

    normals = []

    for i in range(samples_u):

        u_ratio = (i + 0.5) / samples_u
        u = u_min + u_ratio * (u_max - u_min)

        for j in range(samples_v):

            v_ratio = (j + 0.5) / samples_v
            v = v_min + v_ratio * (v_max - v_min)

            point = surface.Value(u, v)

            du = gp_Vec()
            dv = gp_Vec()

            surface.D1(u, v, point, du, dv)

            normal = du.Crossed(dv)

            if normal.Magnitude() < 1e-12:
                continue

            normal.Normalize()

            if face.Orientation() == TopAbs_REVERSED:
                normal.Reverse()

            normals.append((u, v, normal))

    return normals