import json,struct,math,copy,sys
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent
source=Path(sys.argv[1]) if len(sys.argv)>1 else P/'office_fixed.glb'
r=source.read_bytes();l=struct.unpack_from('<I',r,12)[0];base=json.loads(r[20:20+l]);off=20+l;bl=struct.unpack_from('<I',r,off)[0];bb=r[off+8:off+8+bl]
roles=['Coordinator','Methodist','Planner','Curator','Reviewer']
ids={n['name']:i for i,n in enumerate(base['nodes']) if 'name'in n}
def loc(d,n):
 node=d['nodes'][ids[n]]
 return np.array(node.get('translation',np.array(node.get('matrix',np.eye(4).flatten())).reshape(4,4).T[:3,3]),float)
def trs(d,n):
 node=d['nodes'][ids[n]]
 if 'matrix' in node:
  m=np.array(node.pop('matrix')).reshape(4,4).T;assert np.allclose(m[:3,:3],np.eye(3));node['translation']=m[:3,3].tolist()
 return node
def shift(d,n,delta):
 node=d['nodes'][ids[n]]
 if 'matrix'in node: node['matrix'][12:15]=(np.array(node['matrix'][12:15])+delta).tolist()
 else:node['translation']=(loc(d,n)+delta).tolist()
# Give the shared upper corridor room for walking. Chairs move toward desks.
for n in ids:
 if n.startswith(('Methodist_Desk_A_Chair_','Methodist_Desk_B_Chair_','Planner_Desk_A_Chair_')):shift(base,n,[0,0,-.32])
# All agents retain the exact upright V8 FIX geometry. Move spawn points slightly forward.
homes={r:loc(base,'Agent_'+r) for r in roles}
for r in roles[1:]:homes[r][2]=-1.70
for r in roles:trs(base,'Agent_'+r)['translation']=homes[r].tolist()
# Common buffer writer; original meshes and images are not changed.
class Writer:
 def __init__(self):self.d=copy.deepcopy(base);self.b=bytearray(bb)
 def acc(self,data,kind):
  a=np.asarray(data,dtype='<f4');self.b.extend(b'\0'*((-len(self.b))%4));start=len(self.b);self.b.extend(a.tobytes());v=len(self.d['bufferViews']);self.d['bufferViews'].append(dict(buffer=0,byteOffset=start,byteLength=a.nbytes));i=len(self.d['accessors']);it=dict(bufferView=v,componentType=5126,count=len(a),type=kind)
  if kind=='SCALAR':it.update(min=[float(a.min())],max=[float(a.max())])
  self.d['accessors'].append(it);return i
 def clip(self,name,times,tracks):
  a=dict(name=name,samplers=[],channels=[]);ti=self.acc(times,'SCALAR')
  for (n,path),vals in tracks.items():
   trs(self.d,n);out=self.acc(vals,'VEC4' if path=='rotation' else 'VEC3');a['channels'].append(dict(sampler=len(a['samplers']),target=dict(node=ids[n],path=path)));a['samplers'].append(dict(input=ti,output=out,interpolation='LINEAR'))
  self.d.setdefault('animations',[]).append(a)
 def save(self,name):
  self.d['buffers'][0]['byteLength']=len(self.b);js=json.dumps(self.d,separators=(',',':')).encode();js+=b' '*((-len(js))%4);self.b+=b'\0'*((-len(self.b))%4);p=P/name;p.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(js)+len(self.b))+struct.pack('<I4s',len(js),b'JSON')+js+struct.pack('<I4s',len(self.b),b'BIN\0')+self.b)
def q(axis,angle):return np.array([*(np.array(axis)*math.sin(angle/2)),math.cos(angle/2)])
def mul(a,b):
 av=a[:3];bv=b[:3];return np.r_[a[3]*bv+b[3]*av+np.cross(av,bv),a[3]*b[3]-av@bv]
X=(1,0,0);Y=(0,1,0);Z=(0,0,1)
joints=['Body','HeadPivot']+[j+s for s in ['L','R'] for j in ['UpperArm','ForearmPivot','ThighPivot','ShinPivot','FootPivot']]
def pose(state,t,amp=1.):
 v={j:q(X,0) for j in joints};phase=2*math.pi*t/0.92
 def rot(j,axis,a):v[j]=mul(v[j],q(axis,a*amp))
 if state=='walk':
  for side,sign in [('L',1),('R',-1)]:
   a=math.sin(phase)*sign;rot('ThighPivot'+side,X,.37*a);rot('ShinPivot'+side,X,.36*max(0,-a));rot('FootPivot'+side,X,-.10*a);rot('UpperArm'+side,X,-.31*a);rot('ForearmPivot'+side,X,-.10-.11*max(0,a))
  rot('Body',Z,.028*math.sin(phase));rot('HeadPivot',Y,.035*math.sin(phase))
 elif state in ['talk','wave','work','think','listen']:
  w=math.sin(t*5.2);u=.5+.5*math.sin(t*3.1)
  if state=='talk':rot('UpperArmR',Z,.52+.15*w);rot('UpperArmR',X,-.38);rot('ForearmPivotR',X,-.64-.24*u);rot('HeadPivot',X,.09*w);rot('UpperArmL',X,-.14*u)
  if state=='wave':rot('UpperArmR',Z,1.15);rot('ForearmPivotR',Z,.72+.35*w);rot('HeadPivot',Z,.08)
  if state=='work':rot('UpperArmR',X,-.38);rot('ForearmPivotR',X,-.85+.09*w);rot('UpperArmL',X,-.31);rot('ForearmPivotL',X,-.72-.09*w);rot('HeadPivot',X,.14)
  if state=='think':rot('UpperArmL',Z,-.20);rot('UpperArmL',X,-.42);rot('ForearmPivotL',X,-1.22);rot('HeadPivot',Z,.11);rot('HeadPivot',X,.09)
  if state=='listen':rot('HeadPivot',X,.11*max(0,w));rot('Body',Z,.018*w)
 else:rot('Body',Z,.014*math.sin(t*2.));rot('HeadPivot',Y,.035*math.sin(t*1.6))
 return v
# Web runtime clips: previous 20 plus independent Wave, Work, Listen clips.
w=Writer()
for role in roles:
 for st in ['wave','work','listen']:
  ts=np.linspace(0,2.4,30);tr={('Agent_'+role+'_'+j,'rotation'):[] for j in joints}
  for t in ts:
   a=min(1,t/.25,(2.4-t)/.25);v=pose(st,t,a)
   for j in joints:tr[('Agent_'+role+'_'+j,'rotation')].append(v[j])
  w.clip('Agent_'+role+'_'+st.capitalize(),ts,tr)
w.save('office_runtime.glb')
# Timeline: position (x,y-up,z), heading and gestures at timed stops.
D=64.;fps=12;ts=np.linspace(0,D,int(D*fps)+1)
# Linear travel segments with speed based on distance; turns at intermediate waypoints.
# Each schedule item is (start time, end time, target, state, facing yaw or None).
S={r:[] for r in roles}
def at(r,a,b,state,yaw=None):S[r].append((a,b,None,state,yaw))
def go(r,a,b,pts):
 p=np.array(pts,float);length=np.linalg.norm(np.diff(p,axis=0),axis=1);cum=np.r_[0,np.cumsum(length)]/length.sum();
 for i in range(len(length)):S[r].append((a+(b-a)*cum[i],a+(b-a)*cum[i+1],p[i+1],'walk',None))
def face(p,t):return math.atan2(t[0]-p[0],t[2]-p[2])
H=homes;C='Coordinator';M='Methodist';P1='Planner';K='Curator';R='Reviewer'
c_route=[H[C],(-4.95,.09,2.75),(-4.95,.09,1.65),(0,.09,1.65),(0,.09,.27),(0,.29,.10),(0,.44,-.43),(0,.60,-.86),(0,.56,-1.70)]
# Coordinator climbs stairs; talks with planner; returns to reception.
at(C,0,3,'wave',0);go(C,3,19,c_route);at(C,19,22,'wave',-math.pi/2);at(C,22,26,'talk',-math.pi/2);at(C,26,30,'listen',-math.pi/2);at(C,30,33,'think',-math.pi/2);go(C,33,51,list(reversed(c_route)));at(C,51,61,'work',0);at(C,61,64,'idle',0)
# Methodist meets planner, then returns before coordinator arrives.
at(M,0,2,'work',math.pi);go(M,2,7,[H[M],(-3.05,.56,-1.70)]);at(M,7,10,'talk',math.pi/2);at(M,10,13,'listen',math.pi/2);go(M,13,18,[(-3.05,.56,-1.70),H[M]]);at(M,18,34,'work',math.pi);at(M,34,38,'think',math.pi);at(M,38,60,'work',math.pi);at(M,60,64,'idle',0)
at(P1,0,7,'work',math.pi);at(P1,7,10,'listen',-math.pi/2);at(P1,10,13,'talk',-math.pi/2);at(P1,13,19,'think',0);at(P1,19,22,'wave',math.pi/2);at(P1,22,26,'listen',math.pi/2);at(P1,26,30,'talk',math.pi/2);at(P1,30,33,'listen',math.pi/2);at(P1,33,50,'work',math.pi);go(P1,50,53,[H[P1],(-.25,.56,-1.70)]);at(P1,53,56,'think',math.pi);go(P1,56,60,[(-.25,.56,-1.70),H[P1]]);at(P1,60,64,'idle',0)
# Curator and reviewer meet on the upper walkway independently.
at(K,0,9,'work',math.pi);go(K,9,12,[H[K],(3.72,.56,-1.70)]);at(K,12,16,'wave',math.pi/2);at(K,16,20,'talk',math.pi/2);at(K,20,24,'listen',math.pi/2);at(K,24,27,'think',math.pi/2);go(K,27,30,[(3.72,.56,-1.70),H[K]]);at(K,30,60,'work',math.pi);at(K,60,64,'idle',0)
at(R,0,9,'think',math.pi);go(R,9,12,[H[R],(5.10,.56,-1.70)]);at(R,12,16,'wave',-math.pi/2);at(R,16,20,'listen',-math.pi/2);at(R,20,24,'talk',-math.pi/2);at(R,24,27,'listen',-math.pi/2);go(R,27,30,[(5.10,.56,-1.70),H[R]]);at(R,30,60,'work',math.pi);at(R,60,64,'idle',0)
# Demo only contains ONE synchronized animation, eliminating competing actions on import.
w=Writer();w.d['animations']=[];tracks={};route_log={}
for role in roles:
 prefix='Agent_'+role;pos=H[role].copy();prev_yaw=0.;segments=[]
 for a,b,target,state,yaw in S[role]:
  target=pos.copy() if target is None else np.array(target,float)
  if state=='walk':yaw=face(pos,target)
  if yaw is None:yaw=prev_yaw
  yaw=prev_yaw+math.atan2(math.sin(yaw-prev_yaw),math.cos(yaw-prev_yaw));segments.append((a,b,pos.copy(),target,state,prev_yaw,yaw));pos=target;prev_yaw=yaw
 assert np.allclose(pos,H[role]);route_log[role]=[dict(start=round(a,3),end=round(b,3),from_xyz=p.tolist(),to_xyz=end.tolist(),action=st) for a,b,p,end,st,_,_ in segments]
 for key in [(prefix,'translation'),(prefix,'rotation')]+[(prefix+'_'+j,'rotation') for j in joints]:tracks[key]=[]
 bodyloc=loc(w.d,prefix+'_Body');tracks[(prefix+'_Body','translation')]=[]
 prevq=None;idx=0
 for t in ts:
  while idx<len(segments)-1 and t>segments[idx][1]+1e-8:idx+=1
  a,b,p,end,st,y0,y1=segments[idx];dt=max(0,t-a);frac=min(1,dt/max(b-a,1e-6));position=p+(end-p)*frac
  yaw=y0+(y1-y0)*min(1,dt/.35)
  # return to same pose at cycle boundaries
  amp=max(0,min(1,dt/.20,(b-t)/.20,t/.25,(D-t)/.25));phase=t if st=='walk' else dt
  v=pose(st,phase,amp);qr=q(Y,yaw)
  if prevq is not None and qr@prevq<0:qr=-qr
  prevq=qr;tracks[(prefix,'translation')].append(position);tracks[(prefix,'rotation')].append(qr)
  for j in joints:tracks[(prefix+'_'+j,'rotation')].append(v[j])
  tracks[(prefix+'_Body','translation')].append(bodyloc+np.array([0,.028*amp*(1-math.cos(4*math.pi*t/.92)) if st=='walk' else 0,0]))
w.clip('Office_Day_64s',ts,tracks);w.save('office_demo.glb')
(P/'routes.json').write_text(json.dumps({'coordinate_system':'glTF Y-up','duration_seconds':D,'agents':route_log},ensure_ascii=False,indent=2),encoding='utf8')
print('generated demo and runtime')
