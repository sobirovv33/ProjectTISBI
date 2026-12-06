"""Generate walkable raster from the actual active GLB node AABBs. Requires numpy/scipy only for rebuilding."""
import json,struct,math
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.ndimage import label
P=Path(__file__).parent
b=(P/'web/assets/office_runtime.glb').read_bytes();d=json.loads(b[20:20+struct.unpack_from('<I',b,12)[0]])
obstacles=[];names={}
def walk(i,parent,path=''):
 n=d['nodes'][i];name=n.get('name','');path+='/'+name
 if 'matrix' in n:m=np.array(n['matrix']).reshape(4,4).T
 else:
  m=np.eye(4);m[:3,:3]=Rotation.from_quat(n.get('rotation',[0,0,0,1])).as_matrix()@np.diag(n.get('scale',[1,1,1]));m[:3,3]=n.get('translation',[0,0,0])
 w=parent@m;names[name]=w[:3,3].tolist()
 if 'mesh' in n and not any(k in path for k in ['/Agent_','/Roof','/WP_','/Facade_V10','/Toilet_Door/']) and not name.startswith(('Oak_Plank_','Step_','Stair','Platform_Fascia','Rear_Platform','Lobby_Floor','Toilet_Tile_Floor','Toilet_Grout','Office_Base')) and 'Rug' not in name:
  for p in d['meshes'][n['mesh']]['primitives']:
   a=d['accessors'][p['attributes']['POSITION']];lo=a['min'];hi=a['max'];v=np.array([[x,y,z,1] for x in [lo[0],hi[0]] for y in [lo[1],hi[1]] for z in [lo[2],hi[2]]]);v=(w@v.T).T[:,:3];obstacles.append((v.min(0),v.max(0)))
 for c in n.get('children',[]):walk(c,w,path)
for i in d['scenes'][d.get('scene',0)]['nodes']:walk(i,np.eye(4))
step=.2;xs=np.round(np.arange(-9.1,9.11,step),3);zs=np.round(np.arange(-5.5,5.91,step),3);X,Z=np.meshgrid(xs,zs);floor=np.where(Z<=-1.5,.56,.09);ok=np.ones(X.shape,bool);ok&=~((Z>-1.5)&(Z<-.99)) # platform edge
# no access to staircase except explicit connectors
ok&=~((abs(X)<1.78)&(Z> -1.5)&(Z<.56));radius=.19
for lo,hi in obstacles:
 ok&=~((X>=lo[0]-radius)&(X<=hi[0]+radius)&(Z>=lo[2]-radius)&(Z<=hi[2]+radius)&(hi[1]>floor+.10)&(lo[1]<floor+1.52))
# make lower and upper separate components
labs,n=label(ok);print('components',sorted([(int((labs==i).sum()),i) for i in range(1,n+1)],reverse=True)[:12]);
# choose stairs endpoints from exact existing geometry and nearest free cells
points=[]
def nearest(p,condition=None):
 candidates=[]
 for iz,ix in np.argwhere(ok):
  y=float(floor[iz,ix]);v=[float(xs[ix]),y,float(zs[iz])];
  if abs(y-p[1])>.2 or (condition and not condition(v)):continue
  candidates.append((math.dist(p,v),int(iz*len(xs)+ix),v,int(labs[iz,ix])))
 return min(candidates) if candidates else None
bottom=nearest([0,.09,.65]);top=nearest([0,.56,-1.7]);print('stairs',bottom,top)
keep={bottom[3],top[3]};ok&=np.isin(labs,list(keep))
# choose home positions in clear cells, ideally just behind corridor, with reasonable distance.
roles=['Coordinator','Methodist','Planner','Curator','Reviewer'];homes={};zones={}
for role in roles:
 p=names['Agent_'+role]; p2={'Coordinator':p,'Methodist':[-6.7,.56,-2.3],'Planner':[-1.1,.56,-2.7],'Curator':[3.9,.56,-2.5],'Reviewer':[5.0,.56,-2.7]}[role]
 h=nearest(p2);homes[role]=h[1];print(role,p,h)
for zone in ['Reception','MethodRoom','ScheduleRoom','CuratorRoom','MeetingRoom','Kitchen','Toilet','ToiletDoor']:
 p=names['WP_'+zone];h=nearest(p);zones[zone]=h[1];print(zone,p,h)
# each zone gets candidates within 1.8m for visitors; dynamic occupancy chooses open slot.
# exact stair path from V9/V12. Bridges connect only via staircase.
bridge=[bottom[2],[0,.09,.27],[0,.29,.10],[0,.44,-.43],[0,.60,-.86],top[2]]
data={'width':len(xs),'height':len(zs),'origin':[float(xs[0]),float(zs[0])],'step':step,'walkable':[''.join('1' if x else '0' for x in row) for row in ok],'homes':homes,'zones':zones,'stairs':{'bottom':bottom[1],'top':top[1],'path':bridge},'radius':radius,'notes':'Conservative XZ AABB grid on two floor levels; stair connector uses V12 coordinates. Dynamic agent avoidance in browser. Not a full physics engine.'}
(P/'web/assets/nav.json').write_text(json.dumps(data,ensure_ascii=False,indent=2));print('walkable',ok.sum())
