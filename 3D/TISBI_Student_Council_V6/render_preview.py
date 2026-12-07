from pathlib import Path
import math, collections
import numpy as np
import trimesh, vtk
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
P=Path(__file__).resolve().parent
s=trimesh.load(P/'college_runtime.glb',force='scene'); R=trimesh.transformations.rotation_matrix(math.pi/2,[1,0,0])
groups=collections.defaultdict(list); textured=[]
for n in s.graph.nodes_geometry:
 t,k=s.graph[n];g=s.geometry[k].copy();g.apply_transform(R@t);m=g.visual.material
 if getattr(m,'baseColorTexture',None) is not None:textured.append((g,m))
 else:groups[(m.name,tuple(m.baseColorFactor))].append(g)
r=vtk.vtkRenderer();r.SetBackground(.91,.935,.95);r.SetBackground2(.99,.99,.99);r.GradientBackgroundOn()
w=vtk.vtkRenderWindow();w.SetOffScreenRendering(1);w.SetSize(1600,1400);w.SetMultiSamples(4);w.AddRenderer(r)
def actor(g,color,tex=None):
 pts=vtk.vtkPoints();pts.SetData(numpy_to_vtk(np.ascontiguousarray(g.vertices),deep=True));pd=vtk.vtkPolyData();pd.SetPoints(pts)
 f=np.ascontiguousarray(np.column_stack((np.full(len(g.faces),3),g.faces)).ravel(),dtype=np.int64);cells=vtk.vtkCellArray();cells.SetCells(len(g.faces),numpy_to_vtkIdTypeArray(f,deep=True));pd.SetPolys(cells)
 if tex is not None:
  uv=numpy_to_vtk(np.asarray(g.visual.uv,dtype=np.float32),deep=True);uv.SetName('UV');pd.GetPointData().SetTCoords(uv)
 norm=vtk.vtkPolyDataNormals();norm.SetInputData(pd);norm.SetFeatureAngle(45);norm.SplittingOn();norm.ConsistencyOn();norm.Update()
 mp=vtk.vtkPolyDataMapper();mp.SetInputConnection(norm.GetOutputPort());a=vtk.vtkActor();a.SetMapper(mp);p=a.GetProperty();p.SetColor(*(np.array(color[:3])/255));p.SetOpacity(color[3]/255);p.SetAmbient(.57);p.SetDiffuse(.52);p.SetSpecular(.1);p.SetSpecularPower(24)
 if tex is not None:
  arr=np.asarray(tex.convert('RGB'))[::-1].copy();h,ww,_=arr.shape;im=vtk.vtkImageData();im.SetDimensions(ww,h,1);im.GetPointData().SetScalars(numpy_to_vtk(arr.reshape(-1,3),deep=True));t=vtk.vtkTexture();t.SetInputData(im);t.InterpolateOn();a.SetTexture(t);p.SetColor(1,1,1)
 r.AddActor(a)
for (name,c),gs in groups.items():actor(trimesh.util.concatenate(gs),c)
for g,m in textured:actor(g,[255,255,255,255],m.baseColorTexture)
r.AutomaticLightCreationOff()
for pos,intensity in [((-15,5,45),.9),((40,35,35),.50),((5,-25,15),.25)]:
 l=vtk.vtkLight();l.SetPosition(*pos);l.SetFocalPoint(12,-15,0);l.SetIntensity(intensity);l.SetLightTypeToSceneLight();r.AddLight(l)
c=r.GetActiveCamera();c.SetFocalPoint(12.4,-15.1,.6);c.SetPosition(43,-50,57);c.SetViewUp(0,0,1);c.ParallelProjectionOn();c.SetParallelScale(23);r.ResetCameraClippingRange();w.Render()
def save(name):
 im=vtk.vtkWindowToImageFilter();im.SetInput(w);im.Update();wr=vtk.vtkPNGWriter();wr.SetFileName(str(P/name));wr.SetInputConnection(im.GetOutputPort());wr.Write()
save('preview_V6.png')
c.SetPosition(12.4,-15.1,70);c.SetViewUp(0,1,0);c.SetParallelScale(20.0);r.ResetCameraClippingRange();w.Render();save('preview_plan_V6.png')

# Close-up of camera on central block and adjacent finished doorway.
w.SetSize(1200,900);c.SetFocalPoint(16.35,-5.50,1.65);c.SetPosition(22,-1,5.8);c.SetViewUp(0,0,1);c.SetParallelScale(2.4);r.ResetCameraClippingRange();w.Render();save("preview_camera_door_V6.png")
