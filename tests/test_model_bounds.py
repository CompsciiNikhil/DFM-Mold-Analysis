from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.Bnd import Bnd_Box
from OCC.Core.BRepBndLib import brepbndlib

reader = STEPControl_Reader()

if reader.ReadFile("data/Part3.stp") != IFSelect_RetDone:
    raise RuntimeError("STEP file could not be read.")

reader.TransferRoots()
shape = reader.OneShape()

box = Bnd_Box()
brepbndlib.Add(shape, box)

xmin, ymin, zmin, xmax, ymax, zmax = box.Get()

print()
print("MODEL BOUNDS")
print("============")
print(f"X : {xmin:.3f} -> {xmax:.3f}")
print(f"Y : {ymin:.3f} -> {ymax:.3f}")
print(f"Z : {zmin:.3f} -> {zmax:.3f}")

print()
print("MODEL SIZE")
print("==========")
print(f"X : {xmax-xmin:.3f}")
print(f"Y : {ymax-ymin:.3f}")
print(f"Z : {zmax-zmin:.3f}")
