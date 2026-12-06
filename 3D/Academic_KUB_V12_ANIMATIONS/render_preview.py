from pathlib import Path
import vtk, trimesh, numpy as np, math
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
import sys
P=Path(__file__).resolve().parent
source=sys.argv[1]; outfile=sys.argv[2]
s=trimesh.load(P/source,force='scene'); s.apply_transform(trimesh.transformations.rotation_matrix(math.pi/2,[1,0,0]))
ren=vtk.vtkRenderer(); ren.SetBackground(.80,.77,.70); ren.SetUseSSAO(True); ren.SetSSAORadius(.6); ren.SetSSAOBias(.03); ren.SetSSAOKernelSize(64)
win=vtk.vtkRenderWindow(); win.SetOffScreenRendering(1); win.SetSize(1440,1000); win.SetMultiSamples(0); win.AddRenderer(ren)
from collections import defaultdict
batches=defaultdict(list); textured=[]
for n in s.graph.nodes_geometry:
 T,g=s.graph[n]; m=s.geometry[g].copy(); m.apply_transform(T); mat=m.visual.material
 if getattr(mat,'baseColorTexture',None) is not None: textured.append((m,mat)); continue
 color=tuple(np.asarray(mat.baseColorFactor if mat.baseColorFactor is not None else [200,200,200,255],dtype=float)/255)
 batches[color].append(m)
def actor(m,color,texture=None):
 pts=vtk.vtkPoints(); pts.SetData(numpy_to_vtk(np.ascontiguousarray(m.vertices),deep=True)); poly=vtk.vtkPolyData(); poly.SetPoints(pts)
 cells=vtk.vtkCellArray(); faces=np.asarray(m.faces,dtype=np.int64); cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0,len(faces)*3+1,3,dtype=np.int64),deep=True),numpy_to_vtkIdTypeArray(faces.ravel(),deep=True)); poly.SetPolys(cells)
 normals=vtk.vtkPolyDataNormals(); normals.SetInputData(poly); normals.SetFeatureAngle(42); normals.SplittingOn(); normals.ComputePointNormalsOn(); normals.ConsistencyOn()
 if texture is not None: poly.GetPointData().SetTCoords(numpy_to_vtk(np.ascontiguousarray(m.visual.uv,dtype=np.float32),deep=True))
 mapper=vtk.vtkPolyDataMapper(); mapper.SetInputConnection(normals.GetOutputPort()); a=vtk.vtkActor(); a.SetMapper(mapper); p=a.GetProperty(); p.SetColor(*color[:3]); p.SetOpacity(color[3]); p.SetAmbient(.22); p.SetDiffuse(.8); p.SetSpecular(.12); p.SetSpecularPower(22); p.SetInterpolationToPhong()
 if texture is not None:
  img=np.ascontiguousarray(np.flipud(np.array(texture.convert('RGB')))); h,w=img.shape[:2]; vimg=vtk.vtkImageData(); vimg.SetDimensions(w,h,1); vimg.GetPointData().SetScalars(numpy_to_vtk(img.reshape(-1,3),deep=True,array_type=vtk.VTK_UNSIGNED_CHAR)); tex=vtk.vtkTexture(); tex.SetInputData(vimg); tex.InterpolateOn(); a.SetTexture(tex); p.SetColor(1,1,1); p.SetAmbient(.55)
 ren.AddActor(a)
for c,ms in batches.items(): actor(trimesh.util.concatenate(ms),c)
for m,mat in textured: actor(m,(1,1,1,1),mat.baseColorTexture)
ren.AutomaticLightCreationOff()
for pos,intensity in [((-10,-12,20),.95),((11,-5,13),.38),((1,12,12),.34)]:
 l=vtk.vtkLight(); l.SetLightTypeToSceneLight(); l.SetPosition(*pos); l.SetFocalPoint(0,0,0); l.SetIntensity(intensity); ren.AddLight(l)
cam=ren.GetActiveCamera(); cam.SetPosition(16,-23,29); cam.SetFocalPoint(0,0,1.05); cam.SetViewUp(0,0,1); cam.ParallelProjectionOn(); cam.SetParallelScale(10.2); ren.ResetCameraClippingRange(); win.Render(); w=vtk.vtkWindowToImageFilter(); w.SetInput(win); w.Update(); wr=vtk.vtkPNGWriter(); wr.SetFileName(str(P/outfile)); wr.SetInputConnection(w.GetOutputPort()); wr.Write()
print('rendered', P/outfile)
