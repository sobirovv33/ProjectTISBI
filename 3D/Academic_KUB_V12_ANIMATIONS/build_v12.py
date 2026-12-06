"""Extend V11 glTF animation channels, without changing agent joint axes.
Requires Python, numpy and scipy. Run: python build_v12.py ../TISBI_V11 .
"""
import json, struct, math, sys, copy
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation as R
SRC=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent.parent/'TISBI_V11'
OUT=Path(sys.argv[2]) if len(sys.argv)>2 else Path(__file__).parent
OUT.mkdir(parents=True,exist_ok=True)
ROLES=['Coordinator','Methodist','Planner','Curator','Reviewer']
JOINTS=['Body','HeadPivot','UpperArmL','ForearmPivotL','ThighPivotL','ShinPivotL','FootPivotL','UpperArmR','ForearmPivotR','ThighPivotR','ShinPivotR','FootPivotR']
NEW=['SitDown','SitIdle','StandUp','Typing','Read','Write','DrinkCoffee','Handshake','PhoneCall','Celebrate','WalkUpstairs','WalkDownstairs']
DURATION=130
I=np.array([0.,0.,0.,1.]); ZERO=np.zeros(3)
def q(x=0,y=0,z=0):return R.from_euler('xyz',[x,y,z],degrees=True).as_quat()
def smooth(t):t=np.clip(t,0,1);return t*t*(3-2*t)
def blend(a,b,k):
 if len(a)==4 and np.dot(a,b)<0:b=-b
 v=(1-k)*a+k*b
 return v/np.linalg.norm(v) if len(a)==4 else v
class GLB:
 def __init__(self,path):
  raw=path.read_bytes(); n=struct.unpack_from('<I',raw,12)[0];self.d=json.loads(raw[20:20+n]); self.buf=bytearray(raw[28+n:]);self.buf=self.buf[:self.d['buffers'][0]['byteLength']];self.names={n['name']:i for i,n in enumerate(self.d['nodes']) if 'name' in n}
 def node(self,name):return self.d['nodes'][self.names[name]]
 def addnode(self,n,parent):
  i=len(self.d['nodes']);self.d['nodes'].append(n);self.names[n['name']]=i;self.d['nodes'][parent].setdefault('children',[]).append(i);return i
 def acc(self,i):
  a=self.d['accessors'][i];v=self.d['bufferViews'][a['bufferView']];w={'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']];assert a['componentType']==5126;return np.frombuffer(self.buf,dtype='<f4',count=a['count']*w,offset=v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,w).copy()
 def addacc(self,x):
  x=np.asarray(x,dtype='<f4');x=x.reshape(len(x),-1);self.buf.extend(b'\0'*((-len(self.buf))%4));v=len(self.d['bufferViews']);self.d['bufferViews'].append({'buffer':0,'byteOffset':len(self.buf),'byteLength':x.nbytes});self.buf.extend(x.tobytes());i=len(self.d['accessors']);self.d['accessors'].append({'bufferView':v,'componentType':5126,'count':len(x),'type':{1:'SCALAR',3:'VEC3',4:'VEC4'}[x.shape[1]],'min':x.min(axis=0).tolist(),'max':x.max(axis=0).tolist()});return i
 def animation(self,name,tracks):
  a={'name':name,'samplers':[],'channels':[]};cache={}
  for (node,path),(t,v) in tracks.items():
   t=np.asarray(t,dtype=np.float32);v=np.asarray(v,dtype=float)
   if path=='rotation':
    v=v/np.linalg.norm(v,axis=1)[:,None]
    for k in range(1,len(v)):
     if np.dot(v[k],v[k-1])<0:v[k]*=-1
   assert len(t)==len(v) and np.all(np.diff(t)>0) and np.isfinite(v).all()
   key=t.tobytes();
   if key not in cache:cache[key]=self.addacc(t)
   si=len(a['samplers']);a['samplers'].append({'input':cache[key],'output':self.addacc(v),'interpolation':'LINEAR'});a['channels'].append({'sampler':si,'target':{'node':node,'path':path}})
  return a
 def save(self,path):
  self.d['buffers'][0]['byteLength']=len(self.buf);j=json.dumps(self.d,separators=(',',':'),ensure_ascii=False).encode();j+=b' '*((-len(j))%4);bb=bytes(self.buf)+b'\0'*((-len(self.buf))%4);path.write_bytes(struct.pack('<4sII',b'glTF',2,12+8+len(j)+8+len(bb))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(bb),b'BIN\0')+bb)

def prepare(g):
 # Remove every reference to the roof from the active graph. It cannot appear in any scene.
 roof=g.names.get('Roof_V10');
 if roof is not None:
  for n in g.d['nodes']:
   if roof in n.get('children',[]):n['children'].remove(roof)
  for sc in g.d['scenes']:
   if roof in sc.get('nodes',[]):sc['nodes'].remove(roof)
 # New transform for seated offset, independent of root navigation.
 for role in ROLES:
  p='Agent_'+role+'_';root=g.names['Agent_'+role];kids=g.d['nodes'][root]['children'][:];g.d['nodes'][root]['children']=[];off=g.addnode({'name':p+'PoseOffset','translation':[0,0,0],'children':kids},root)
  fore=g.names[p+'ForearmPivotR'];
  # props share existing geometry and materials; hidden by tiny scale until clip needs them.
  hand=g.node(p+'V11_HandR'); ac=g.d['accessors'][g.d['meshes'][hand['mesh']]['primitives'][0]['attributes']['POSITION']];c=(np.array(ac['min'])+np.array(ac['max']))/2
  for name,src,offset,rot,scale in [('Cup','Kitchen_Cup',[.055,0,.065],q(),[1,1,1]),('Book','Meeting_Notebook_0_0',[0,0,.075],q(0,0,0),[.72,.72,.72]),('Phone','Meeting_Notebook_0_0',[0,0,.045],q(),[.27,.33,.45])]:
   idx=g.addnode({'name':p+'Prop'+name,'mesh':g.node(src)['mesh'],'translation':(c+offset).tolist(),'rotation':rot.tolist(),'scale':[.0001]*3,'extras':{'visibleScale':scale}},fore)
 # Correct the orientation of the two chairs used in the new demo, and lower their seats for the stylized figures.
 for prefix in ['Planner_Desk_A_Chair','Methodist_Desk_B_Chair']:
  seat=g.node(prefix+'_Seat');cx,cy,cz=seat['matrix'][12:15];floor=.56
  for name,i in list(g.names.items()):
   if not name.startswith(prefix+'_'):continue
   n=g.d['nodes'][i];m=np.array(n['matrix']).reshape(4,4).T; pivot=np.array([cx,floor,cz]);v=m[:3,3]-pivot;v[1]*=.70; m[1,:3]*=.70
   if name.endswith('_Back'):v[2]*=-1
   m[:3,3]=pivot+v;n['matrix']=m.T.ravel().tolist()
 # Toilet door hinge: rest = closed, opens into room along +Z.
 door=g.node('Toilet_Door');door['translation']=door.pop('matrix')[12:15];door['rotation']=q(0,90,0).tolist()
 # Cup on counter stays in place; hand prop is animated independently.

def pose(action,t,role):
 # pose vectors are in the actual Y-up joint hierarchy (not Blender bone Euler angles).
 a={j:I.copy() for j in JOINTS};off=ZERO.copy(); props={k:np.full(3,.0001) for k in ['Cup','Book','Phone']}; ph=2*math.pi*t
 def setj(j,x=0,y=0,z=0):a[j]=q(x,y,z)
 def sit(k=1):
  off[1]=-.055*k
  for s in 'LR':setj('ThighPivot'+s,-90*k);setj('ShinPivot'+s,90*k);setj('FootPivot'+s,0)
  setj('Body',8*k)
 if action in ('SitDown','SitIdle','StandUp','Typing','ReadSeated','WriteSeated'):
  k=smooth(t) if action=='SitDown' else 1-smooth(t) if action=='StandUp' else 1
  sit(k)
 if action in ('Typing',):
  setj('HeadPivot',12+3*math.sin(ph));
  for s,sg in [('L',-1),('R',1)]:setj('UpperArm'+s,-42,0,-sg*7);setj('ForearmPivot'+s,-46+6*math.sin(ph*4+sg),0,0)
 if action in ('Read','ReadSeated','Write','WriteSeated'):
  setj('HeadPivot',19+3*math.sin(ph));setj('UpperArmR',-40,0,-12);setj('ForearmPivotR',-75+2*math.sin(ph),0,-8);setj('UpperArmL',-37,0,12);setj('ForearmPivotL',-70+(7*math.sin(ph*4) if action.startswith('Write') else 0),0,10);props['Book']=np.full(3,.72)
 if action=='DrinkCoffee':
  k=smooth(min(t*4,1,(1-t)*4));setj('UpperArmR',-40-12*k,0,-12);setj('ForearmPivotR',-35-53*k,0,-10);setj('HeadPivot',-8*k);props['Cup']=np.ones(3)
 if action=='PhoneCall':
  setj('UpperArmR',-43,0,25);setj('ForearmPivotR',-114,0,-30);setj('HeadPivot',0,0,-8);setj('UpperArmL',-20+8*math.sin(ph),0,10);props['Phone']=np.array([.27,.33,.45])
 if action=='Handshake':
  k=smooth(min(t*4,1,(1-t)*4));setj('UpperArmR',(-72+6*math.sin(ph*3))*k,0,-12*k);setj('ForearmPivotR',-22*k,0,-6*k);setj('HeadPivot',5*math.sin(ph))
 if action=='Celebrate':
  k=smooth(min(t*4,1,(1-t)*4));setj('UpperArmL',-105*k,0,-28*k);setj('UpperArmR',-105*k,0,28*k);setj('ForearmPivotL',-35*k);setj('ForearmPivotR',-35*k);off[1]=.06*k*abs(math.sin(ph*3))
 if action in ('Walk','WalkUpstairs','WalkDownstairs'):
  amp=38 if action!='Walk' else 30
  for s,sg in [('L',1),('R',-1)]:
   v=sg*math.sin(ph);setj('ThighPivot'+s,amp*v);setj('ShinPivot'+s,max(0,-v)*45);setj('FootPivot'+s,-10*v);setj('UpperArm'+s,-23*v);setj('ForearmPivot'+s,-8)
  off[1]=.025*abs(math.sin(ph*2))
 if action=='Wave':setj('UpperArmR',-115,0,30);setj('ForearmPivotR',-40,0,18*math.sin(ph*2))
 if action=='Idle':setj('HeadPivot',2*math.sin(ph));setj('Body',1.5*math.sin(ph))
 return a,off,props

def local_tracks(g,role,action,seconds):
 p='Agent_'+role+'_';ts=np.linspace(0,seconds,round(seconds*16)+1); vals=[pose(action,float(t/seconds),role) for t in ts]; tr={}
 for j in JOINTS:tr[g.names[p+j],'rotation']=(ts,[v[0][j] for v in vals])
 tr[g.names[p+'PoseOffset'],'translation']=(ts,[v[1] for v in vals])
 for k in ['Cup','Book','Phone']:tr[g.names[p+'Prop'+k],'scale']=(ts,[v[2][k] for v in vals])
 return tr

def door_track(g,opening):
 ts=np.array([0,.25,.5,.75,1.]);return {(g.names['Toilet_Door'],'rotation'):(ts,[q(0,90*(1-smooth(t)) if opening else 90*smooth(t),0) for t in ts])}

def runtime():
 g=GLB(SRC/'office_runtime.glb');prepare(g)
 # Existing actions retained; append new independent clips.
 for role in ROLES:
  for action in NEW:
   sec=1.2 if action in ('SitDown','StandUp','WalkUpstairs','WalkDownstairs') else 2 if action in ('SitIdle','Typing','Read','Write','Handshake','Celebrate') else 3
   g.d['animations'].append(g.animation('Agent_'+role+'_'+action,local_tracks(g,role,action,sec)))
 for opening in [True,False]:g.d['animations'].append(g.animation('Toilet_Door_'+('Open' if opening else 'Close'),door_track(g,opening)))
 g.save(OUT/'office_runtime.glb');return g

# Demo continuation: keyframed routes and activities, seconds 64..130.
# Each record: t0,t1,position0,position1,yaw0,yaw1,action.
def timeline(home):return {'pos':np.array(home,float),'yaw':0.,'t':64.,'segments':[]}
def segment(s,end,pos=None,yaw=None,act='Idle'):
 start=s['t'];p=s['pos'];n=p.copy() if pos is None else np.array(pos,float);y=s['yaw']; target=y if yaw is None else yaw
 target=y+((target-y+180)%360-180)
 s['segments'].append((start,end,p.copy(),n.copy(),y,target,act));s.update(t=end,pos=n,yaw=target)
def move(s,end,pos,act='Walk'):
 v=np.array(pos)-s['pos'];yaw=math.degrees(math.atan2(v[0],v[2])) if np.linalg.norm(v[[0,2]])>.001 else s['yaw'];segment(s,end,pos,yaw,act)
def wait(s,end,act='Idle',yaw=None):segment(s,end,None,yaw,act)

def demo_segments(g):
 S={r:timeline(g.node('Agent_'+r)['translation']) for r in ROLES}
 s=S['Coordinator'];h=s['pos'].copy();wait(s,65);move(s,69,[-4.95,.09,2.75]);move(s,71,[-4.95,.09,1.65]);move(s,84,[7.55,.09,1.65]);move(s,86,[7.95,.09,.45]);wait(s,87,'Idle',90);wait(s,93,'DrinkCoffee',90);move(s,96,[7.58,.09,2.12]);wait(s,97,'Idle',0);move(s,99,[7.58,.13,3.77]);wait(s,104,'Idle',90);move(s,106,[7.58,.09,2.12]);move(s,107,[7.55,.09,1.65]);move(s,120,[-4.95,.09,1.65]);move(s,122,[-4.95,.09,2.75]);move(s,126,h);wait(s,128,'Wave',0);wait(s,130,'Idle',0)
 # Two workstations: chair back positions corrected; approach from side.
 for r,seat,action,activity_start in [('Planner',[-2.25,.56,-2.55],'Typing',70),('Methodist',[-5.95,.56,-2.40],'ReadSeated',73)]:
  s=S[r];h=s['pos'].copy();wait(s,65);move(s,67,[seat[0]+.6,.56,-1.7]);move(s,69,[seat[0]+.6,.56,seat[2]]);wait(s,activity_start+1,'Idle',180);segment(s,activity_start+2.5,seat,180,'SitDown');wait(s,91,action,180);wait(s,94,'WriteSeated' if r=='Methodist' else 'Typing',180);segment(s,95.5,[seat[0]+.6,.56,seat[2]],180,'StandUp');wait(s,97,'Idle');move(s,99,[seat[0]+.6,.56,-1.7]);move(s,101,h);wait(s,110,'PhoneCall' if r=='Planner' else 'Read',0);wait(s,130,'Idle',0)
 # Paired interaction across the clear front walkway, followed by celebration.
 s=S['Curator'];h=s['pos'].copy();wait(s,75);move(s,79,[3.98,.56,-1.7]);wait(s,81,'Idle',90);wait(s,84,'Handshake',90);wait(s,90,'Celebrate',90);move(s,94,h);wait(s,130,'Idle',0)
 s=S['Reviewer'];h=s['pos'].copy();wait(s,75);move(s,79,[4.88,.56,-1.7]);wait(s,81,'Idle',-90);wait(s,84,'Handshake',-90);wait(s,90,'Celebrate',-90);move(s,94,h);wait(s,130,'Idle',0)
 return S

def sample_seg(seg,t,role):
 a,b,p,n,y,z,act=seg;u=np.clip((t-a)/(b-a),0,1);pos=(1-u)*p+u*n;rot=q(0,y+(z-y)*smooth(min(u*4,1)),0)
 period=1.15 if act=='Walk' else 2.7 if act in ('DrinkCoffee','PhoneCall','Read','ReadSeated','WriteSeated') else 1.5
 phase=u if act in ('SitDown','StandUp','Handshake') else ((t-a)/period)%1
 if act in ('SitDown','StandUp','Handshake'):phase=u
 js,off,props=pose(act,phase,role)
 if act not in ('SitDown','StandUp','SitIdle','Typing','ReadSeated','WriteSeated'):
  k=min(1,(t-a)/.22,(b-t)/.22);k=max(0,k)
  js={j:blend(I,v,k) for j,v in js.items()};off*=k
  props={j:blend(np.full(3,.0001),v,k) for j,v in props.items()}
 return pos,rot,js,off,props

def demo():
 g=GLB(SRC/'office_demo.glb');old=g.d['animations'][0];oldtracks={}
 for ch in old['channels']:
  sm=old['samplers'][ch['sampler']];oldtracks[ch['target']['node'],ch['target']['path']]=(g.acc(sm['input']).ravel(),g.acc(sm['output']))
 prepare(g); S=demo_segments(g); tracks={}; ts=np.arange(64, DURATION+1e-7,1/16.)
 for role,s in S.items():
  p='Agent_'+role+'_';root=g.names['Agent_'+role];keys=[(root,'translation'),(root,'rotation')]+[(g.names[p+j],'rotation') for j in JOINTS]+[(g.names[p+'PoseOffset'],'translation')]+[(g.names[p+'Prop'+j],'scale') for j in ('Cup','Book','Phone')]
  values=[[] for _ in keys];segs=s['segments'];ix=0
  for t in ts:
   while ix<len(segs)-1 and t>segs[ix][1]+1e-8:ix+=1
   pos,rot,js,off,pr=sample_seg(segs[ix],float(t),role); vv=[pos,rot]+[js[j] for j in JOINTS]+[off]+[pr[j] for j in ('Cup','Book','Phone')]
   for l,v in zip(values,vv):l.append(v)
  for key,v in zip(keys,values):
   v=np.asarray(v)
   if key in oldtracks:
    t0,v0=oldtracks.pop(key);tracks[key]=(np.r_[t0,ts[1:]],np.vstack([v0,v[1:]]))
   else:tracks[key]=(np.r_[0.,ts],np.vstack([v[0],v]))
 # Keep body bob translation and any prior channels, returning to rest after previous clip.
 for key,(t,v) in oldtracks.items():tracks[key]=(np.r_[t,DURATION],np.vstack([v,v[-1]]))
 # Door: open before entry, close after, open again before exiting, close at end.
 tt=np.array([0,96,97,99.4,100.4,104,105,106.5,107.5,DURATION]);angles=[90,90,0,0,90,90,0,0,90,90];tracks[g.names['Toilet_Door'],'rotation']=(tt,[q(0,a,0) for a in angles])
 g.d['animations']=[g.animation('Office_Day_V12_130s',tracks)];g.save(OUT/'office_demo.glb')
 data={'coordinate_system':'glTF Y-up','duration_seconds':DURATION,'base_demo_seconds':64,'extension':{r:[{'start':a,'end':b,'from_xyz':p.tolist(),'to_xyz':n.tolist(),'from_yaw':y,'to_yaw':z,'action':act} for a,b,p,n,y,z,act in s['segments']] for r,s in S.items()},'note':'Scripted waypoints; collision checks and automatic navigation are V13.'};(OUT/'routes_v12.json').write_text(json.dumps(data,ensure_ascii=False,indent=2));return g
if __name__=='__main__':
 r=runtime();d=demo();print('runtime clips',len(r.d['animations']),'demo channels',len(d.d['animations'][0]['channels']))
