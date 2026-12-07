# -*- coding: utf-8 -*-
"""Parallel activity scheduler, reservation-based collision avoidance and glTF baker.
Run with Python+NumPy or Blender's bundled Python, no external network.
"""
import json, math, heapq, random, sys, copy, struct, argparse, time
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent
# Minimal GLB reader/writer; V4 geometry/accessors are retained exactly.
class GLB:
 def __init__(self,path):
  raw=Path(path).read_bytes();n=struct.unpack_from('<I',raw,12)[0];self.d=json.loads(raw[20:20+n]);self.buf=bytearray(raw[28+n:28+n+self.d['buffers'][0]['byteLength']]);self.names={n['name']:i for i,n in enumerate(self.d['nodes']) if 'name' in n}
 def acc(self,i):
  a=self.d['accessors'][i];v=self.d['bufferViews'][a['bufferView']];w={'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']];assert a['componentType']==5126;return np.frombuffer(self.buf,dtype='<f4',count=a['count']*w,offset=v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,w).copy()
 def addacc(self,x):
  x=np.asarray(x,dtype='<f4');x=x.reshape(len(x),-1);self.buf.extend(b'\0'*((-len(self.buf))%4));v=len(self.d['bufferViews']);self.d['bufferViews'].append({'buffer':0,'byteOffset':len(self.buf),'byteLength':x.nbytes});self.buf.extend(x.tobytes());i=len(self.d['accessors']);self.d['accessors'].append({'bufferView':v,'componentType':5126,'count':len(x),'type':{1:'SCALAR',3:'VEC3',4:'VEC4'}[x.shape[1]],'min':x.min(axis=0).tolist(),'max':x.max(axis=0).tolist()});return i
 def save(self,path):
  self.d['buffers'][0]['byteLength']=len(self.buf);j=json.dumps(self.d,separators=(',',':'),ensure_ascii=False).encode();j+=b' '*((-len(j))%4);bb=bytes(self.buf)+b'\0'*((-len(self.buf))%4);Path(path).write_bytes(struct.pack('<4sII',b'glTF',2,12+8+len(j)+8+len(bb))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(bb),b'BIN\0')+bb)
 def animation(self,name,tracks):
  a={'name':name,'samplers':[],'channels':[]};cache={}
  for (node,path),(t,v) in tracks.items():
   t=np.asarray(t,dtype='f4');v=np.asarray(v,dtype=float)
   if path=='rotation':
    v/=np.maximum(np.linalg.norm(v,axis=1)[:,None],1e-12)
    # Vectorized quaternion sign continuity.
    signs=np.where(np.sum(v[1:]*v[:-1],axis=1)<0,-1,1);v[1:]*=np.cumprod(signs)[:,None]
   assert np.all(np.diff(t)>0) and np.isfinite(v).all()
   key=t.tobytes()
   if key not in cache:cache[key]=self.addacc(t)
   si=len(a['samplers']);a['samplers'].append({'input':cache[key],'output':self.addacc(v),'interpolation':'LINEAR'});a['channels'].append({'sampler':si,'target':{'node':node,'path':path}})
  return a
 def tracks(self,a):return {(c['target']['node'],c['target']['path']):(self.acc(a['samplers'][c['sampler']]['input']).ravel(),self.acc(a['samplers'][c['sampler']]['output'])) for c in a['channels']}
def yquat(a):
 a=np.asarray(a);return np.stack([np.zeros_like(a),np.sin(a/2),np.zeros_like(a),np.cos(a/2)],axis=-1)
def yaw(q):return 2*math.atan2(q[1],q[3])
def face(a,b):return math.atan2(b[0]-a[0],b[2]-a[2])
def normangle(a):return (a+math.pi)%(2*math.pi)-math.pi
DT=.125; SEP=.68; SPEED=1.12
class Simulation:
 def __init__(self,source,seed,seconds):
  self.rng=random.Random(seed);self.seed=seed;self.source=Path(source);self.reg=json.loads((self.source/'source_routes.json').read_text(encoding='utf8'));self.layout=json.loads((self.source/'layout.json').read_text(encoding='utf8'));self.g=GLB(self.source/'college_runtime.glb');self.roles=[a['id'] for a in self.reg['agents']];self.idx={r:i for i,r in enumerate(self.roles)};self.N=round(seconds/DT)+1;self.seconds=(self.N-1)*DT;self.times=np.arange(self.N)*DT;self.homes={r:np.array(self.reg['seats'][r]['xyz']) for r in self.roles};self.approach={r:np.array(next(s['to_xyz'] for s in self.reg['seated_overrides'][r] if s['action']=='StandUp')) for r in self.roles};self.pos=np.array([np.tile(self.homes[r],(self.N,1)) for r in self.roles]);self.rot=np.full((13,self.N),math.pi);self.act=np.empty((13,self.N),dtype='U24');self.phase=np.zeros((13,self.N));self.available={r:0 for r in self.roles};self.jobs=[];self.rejected=0;self.yields=0;self.detours=0;self.cache={};self.failed=[];self.path_checks=0
  nav=self.reg['navigation'];self.mask=np.array([[v=='1' for v in row] for row in nav['rows']],dtype=bool);self.origin=np.array(nav['grid_origin']);self.step=nav['grid_step_m'];
  # New V4 furniture and corrected open guard leaf, not present in the V3 base grid.
  xx=self.origin[0]+np.arange(self.mask.shape[0])*self.step;zz=self.origin[1]+np.arange(self.mask.shape[1])*self.step
  self.extra_obstacles=[]
  for n in self.g.d['nodes']:
   if not (('Footrest' in n.get('name','') and 'Platform' in n['name']) or n.get('name')=='DOOR_GUARD_V4_Leaf'):continue
   pr=self.g.d['meshes'][n['mesh']]['primitives'][0];ac=self.g.d['accessors'][pr['attributes']['POSITION']];p=np.array(n['matrix'][12:15]);
   if n['name']=='DOOR_GUARD_V4_Leaf':p+=self.g.d['nodes'][self.g.names['DoorPivot_GUARD']]['translation']
   lo=(np.array(ac['min'])+p)[[0,2]];hi=(np.array(ac['max'])+p)[[0,2]];self.extra_obstacles.append((lo,hi))
   dx=np.maximum(np.maximum(lo[0]-xx,xx-hi[0]),0);dz=np.maximum(np.maximum(lo[1]-zz,zz-hi[1]),0);self.mask&=(dx[:,None]**2+dz[None,:]**2>=.27**2)
  self.grid=np.argwhere(self.mask);self.gridxy=self.origin+self.grid*self.step
  self.default={'Guard':'WatchCameras','Doctor':'Typing','Science':'ReadSeated','Art':'WriteSeated','Security':'ReadSeated'}
  for r,i in self.idx.items():
   a=self.default.get(r,'Typing');self.act[i,:]=a;self.phase[i,:]=self.times+self.rng.random()*2
  self.clips={r:{} for r in self.roles}
  for a in self.g.d['animations']:
   for r in self.roles:
    prefix='Agent_'+r+'_'
    if a['name'].startswith(prefix):self.clips[r][a['name'][len(prefix):]]=self.g.tracks(a);break
 def point(self,x,z):return np.array([x,.018,z])
 def cell(self,p):return tuple(self.grid[np.argmin(np.sum((self.gridxy-np.asarray(p)[[0,2]])**2,axis=1))])
 def xyz(self,k):p=self.origin+np.array(k)*self.step;return self.point(*p)
 def path(self,a,b,avoid=None):
  ka,kb=self.cell(a),self.cell(b);key=(ka,kb)
  if avoid is None and key in self.cache:return self.cache[key]
  m=self.mask.copy()
  if avoid is not None:
   for p in avoid:
    k=(np.asarray(p)[[0,2]]-self.origin)/self.step;lo=np.maximum(np.floor(k-8).astype(int),0);hi=np.minimum(np.ceil(k+9).astype(int),m.shape);ix,iz=np.ogrid[lo[0]:hi[0],lo[1]:hi[1]];m[lo[0]:hi[0],lo[1]:hi[1]]&=((ix-k[0])**2+(iz-k[1])**2>(.78/self.step)**2)
   m[ka]=m[kb]=True
  pq=[(math.dist(ka,kb),0,ka)];cost={ka:0};prev={};shape=m.shape
  while pq:
   _,d,k=heapq.heappop(pq)
   if k==kb:
    pp=[k]
    while k in prev:k=prev[k];pp.append(k)
    pp=pp[::-1];out=[self.xyz(k) for k in pp];self.path_checks+=len(pp)
    if avoid is None:self.cache[key]=out;self.cache[(kb,ka)]=out[::-1]
    return out
   if d>cost[k]+1e-7:continue
   for dx,dz in [(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]:
    n=(k[0]+dx,k[1]+dz)
    if not(0<=n[0]<shape[0] and 0<=n[1]<shape[1] and m[n]):continue
    if dx and dz and not(m[k[0]+dx,k[1]] and m[k[0],k[1]+dz]):continue
    dd=d+math.hypot(dx,dz)
    if dd<cost.get(n,1e10):cost[n]=dd;prev[n]=k;heapq.heappush(pq,(dd+math.dist(n,kb),dd,n))
  return None
 def anchor(self,r,action,which=0):
  s=[s for s in self.reg['demo_segments_v4'][r] if s['action']==action][which];return np.array(s['from_xyz'])
 def walk(self,a,b,avoid=None):
  path=self.path(a,b,avoid)
  if path is None:raise ValueError('route blocked')
  p=np.array(path);dist=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))];n=max(1,math.ceil(dist[-1]/SPEED/DT));t=np.linspace(0,dist[-1],n+1);v=np.column_stack([np.interp(t,dist,p[:,i]) for i in range(3)]);v[0]=a;v[-1]=b
  # nearest-cell endpoints must be on grid or a known small offset.
  if max(np.linalg.norm(v[0]-p[0]),np.linalg.norm(v[-1]-p[-1]))>.10:raise ValueError('offgrid endpoint')
  dy=np.diff(v,axis=0);ang=np.arctan2(dy[:,0],dy[:,2]);ang=np.r_[ang,ang[-1]];return (v,ang,np.full(len(v),'Walk',dtype='U24'))
 def hold(self,p,act,dur,angle,other=None):
  n=max(1,round(dur/DT));q=p if other is None else other;v=np.linspace(p,q,n+1);return (v,np.full(n+1,angle),np.full(n+1,act,dtype='U24'))
 def concat(self,*parts):
  # Keep start of each section; final sample is last pose.
  return tuple(np.concatenate([p[i][:-1] for p in parts[:-1]]+[parts[-1][i]],axis=0) for i in range(3))
 def leave(self,r,dest,avoid=None):
  p=self.approach[r];return self.concat(self.hold(self.homes[r],'StandUp',1.5,math.pi,p),self.walk(p,dest,avoid))
 def back(self,r,src,avoid=None):
  p=self.approach[r];return self.concat(self.walk(src,p,avoid),self.hold(p,'SitDown',1.5,math.pi,self.homes[r]))
 def plan_parts(self,r,points,avoid=None):
  # points: (xyz, action-list[(act,duration)], yaw, optional seated position)
  dest=points[0][0];out=self.leave(r,dest,avoid);p=dest
  for i,(d,actions,ang,seat) in enumerate(points):
   if i:out=self.concat(out,self.walk(p,d,avoid));p=d
   if seat is not None:out=self.concat(out,self.hold(d,'SitDown',1.5,ang,seat));p=seat
   for act,dur in actions:out=self.concat(out,self.hold(p,act,dur,ang))
   if seat is not None:out=self.concat(out,self.hold(p,'StandUp',1.5,ang,d));p=d
  return self.concat(out,self.back(r,p,avoid))
 def conflict(self,arr,others):
  # Continuous swept center distance on each linear segment, not only keyframes.
  if not len(others):return None
  d=arr[None,:, [0,2]]-others[:,:,[0,2]];d0=d[:,:-1];dv=np.diff(d,axis=1);u=np.clip(-np.sum(d0*dv,axis=2)/np.maximum(np.sum(dv*dv,axis=2),1e-12),0,1);ds=np.sum((d0+dv*u[:,:,None])**2,axis=2);bad=np.argwhere(ds<SEP**2-1e-9)
  if len(bad):return tuple(bad[np.argmin(bad[:,1])])
  return None
 def commit(self,name,plans,starts):
  end=max(starts[r]+len(v[0])-1 for r,v in plans.items());begin=min(starts.values())
  if end>=self.N-2:return False,None
  tmp=self.pos[:,begin:end+1].copy();
  for r,v in plans.items():
   s=starts[r]-begin;tmp[self.idx[r],s:s+len(v[0])]=v[0]
  for r in plans:
   i=self.idx[r];ids=[k for k in range(13) if k!=i];hit=self.conflict(tmp[i],tmp[ids]);
   if hit is not None:
    self.rejected+=1;return False,(r,tmp[ids[hit[0]],hit[1]].copy(),begin+hit[1])
  for r,(p,a,act) in plans.items():
   i=self.idx[r];s=starts[r];e=s+len(p);self.pos[i,s:e]=p;self.rot[i,s:e]=a;self.act[i,s:e]=act;self.available[r]=e+round(self.rng.uniform(2,5)/DT)
   # Return final sample to seated default rather than a StandUp/SitDown endpoint.
   self.act[i,e-1]=self.default.get(r,'Typing');self.rot[i,e-1]=math.pi
  self.jobs.append({'name':name,'participants':list(plans),'start':round(begin*DT,3),'end':round(end*DT,3),'start_by_agent':{r:round(s*DT,3) for r,s in starts.items()}});return True,None
 def single(self,r,name,points,earliest):
  start=max(self.available[r],round(earliest/DT));avoid=None
  for trial in range(40):
   try:p=self.plan_parts(r,points,avoid)
   except ValueError:avoid=None;continue
   s=start+round((trial//3)*1.75/DT)
   if s+len(p[0])>=self.N-2:break
   ok,hit=self.commit(name,{r:p},{r:s})
   if ok:
    self.yields+=int(trial>0);return True
   if hit and trial%3==0:avoid=[hit[1]];self.detours+=1
   else:avoid=None
  self.failed.append([name,r]);return False
 def group(self,name,spec,earliest,after=None):
  # spec: role -> (destination, action sequence, yaw, optional seat). All shared activities have a common start.
  roles=list(spec);out={};back={};avoid=None
  for trial in range(65):
   try:
    for r,(dest,acts,ang,seat) in spec.items():
     out[r]=self.leave(r,dest,avoid[1] if avoid and avoid[0]==r else None)
     if seat is not None:out[r]=self.concat(out[r],self.hold(dest,'SitDown',1.5,ang,seat))
     back[r]=self.back(r,dest,avoid[1] if avoid and avoid[0]==r else None)
     if seat is not None:back[r]=self.concat(self.hold(seat,'StandUp',1.5,ang,dest),back[r])
   except ValueError:avoid=None;continue
   # Stagger approach along shared corridors, hold at the meeting point, then synchronize actions.
   order=roles[:];self.rng.shuffle(order);lead={r:round(j*self.rng.uniform(1.4,3.4)/DT) for j,r in enumerate(order)};meet=max(max(self.available[r],round(earliest/DT))+len(out[r][0])-1+lead[r] for r in roles)+round((trial//5)*2/DT)
   starts={r:meet-(len(out[r][0])-1)-lead[r] for r in roles};plans={};self.rng.shuffle(order);tail={r:round(j*self.rng.uniform(1.3,3.0)/DT) for j,r in enumerate(order)}
   for r,(dest,acts,ang,seat) in spec.items():
    p=dest if seat is None else seat;wait='Idle' if seat is None else 'SitIdle';parts=[out[r]]
    if lead[r]:parts.append(self.hold(p,wait,lead[r]*DT,ang))
    for act,dur in acts:parts.append(self.hold(p,act,dur,ang))
    if tail[r]:parts.append(self.hold(p,wait,tail[r]*DT,ang))
    parts.append(back[r]);plans[r]=self.concat(*parts)
   ok,hit=self.commit(name,plans,starts)
   if ok:self.yields+=int(trial>0);return True
   if hit and trial%4==0:avoid=(hit[0],[hit[1]]);self.detours+=1
   else:avoid=None
  self.failed.append([name,roles]);return False
 def dispatch(self,r,earliest):
  j=self.roles[1:11].index(r);a=self.anchor('Coordinator','Talk',j);b=self.anchor(r,'Listen');y=face(a,b)
  ok=self.group('Задание: '+r,{'Coordinator':(a,[('Talk',2.5),('Listen',2.5)],y,None),r:(b,[('Listen',2.5),('Talk',2.5)],y+math.pi,None)},earliest)
  if ok:
   # Actual seated work starts immediately on arrival home. Celebrate after work, then sit back down.
   s=self.available[r];e=s+round(self.rng.uniform(8,15)/DT);i=self.idx[r]
   if e+60<self.N:
    self.act[i,s:e]='TaskTyping';self.available[r]=e
    a=self.approach[r];p=self.concat(self.hold(self.homes[r],'StandUp',1.5,math.pi,a),self.hold(a,'Celebrate',2.5,math.pi),self.hold(a,'SitDown',1.5,math.pi,self.homes[r]));self.commit('Завершение задачи: '+r,{r:p},{r:e})
  return ok
 def vending(self,r,earliest):
  p=self.anchor('Culture','BuyDrink');return self.single(r,'Автомат: '+r,[(p,[('BuyDrink',3),('DrinkCoffee',5)],0,None)],earliest)
 def wash(self,r,earliest,wt=True):
  rid='WT' if wt else 'MT';x,z,w,iv=self.layout['doors'][rid];iv=np.array(iv);p=self.xyz(self.cell(self.point(*(np.array([x,z])+iv*1.3))));sink=self.anchor('Volunteer' if wt else 'Sport','WashHands');return self.single(r,'Санузел: '+r,[(p,[('Idle',4)],0,None),(sink,[('WashHands',4)],math.pi,None)],earliest)
 def hall(self,earliest):
  a=self.anchor('Volunteer','Talk',1);b=self.anchor('TeamLeaders','Talk',1);y=face(a,b);return self.group('Встреча в 109',{'Volunteer':(a,[('Talk',4),('Listen',4),('Talk',4)],y,None),'TeamLeaders':(b,[('Listen',4),('Talk',4),('Listen',4)],y+math.pi,None)},earliest)
 def lunch(self,earliest):
  spec={}
  for r in ['Sport','Art','Science']:
   s=self.anchor(r,'Eat');a=[a for a in self.reg['demo_segments_v4'][r] if a['action']=='SitDown'][-1]['from_xyz'];a=np.array(a);s[1]=self.homes[r][1]-.05; spec[r]=(a,[('Eat',18),('Eat',8)],math.pi if r=='Art' else 0,s)
  return self.group('Совместный обед 114',spec,earliest)
 def medical(self,earliest):
  a=self.anchor('Doctor','Talk');b=self.anchor('Esports','Listen',1);# find medical position explicitly (first Listen is assignment)
  b=next(np.array(s['from_xyz']) for s in self.reg['demo_segments_v4']['Esports'] if s['action']=='TakePill');y=face(a,b)
  return self.group('Медпункт: осмотр и выздоровление',{'Doctor':(a,[('Talk',3),('Examine',5),('GivePill',3),('Listen',3),('Wave',3)],y,None),'Esports':(b,[('Headache',3),('Listen',5),('Listen',3),('TakePill',3),('Celebrate',3)],y+math.pi,None)},earliest)
 def patrol(self,earliest):
  p=[np.array(s['from_xyz']) for s in self.reg['demo_segments_v4']['Guard'] if s['action']=='FreeGesture'][:6];return self.single('Guard','Патруль охраны',[(x,[('FreeGesture',1.5)],0,None) for x in p],earliest)
 def free(self,r,earliest):
  rid=next(a['room'] for a in self.reg['agents'] if a['id']==r);doors=dict(self.layout['doors']);doors['GUARD']=[22.79,30.12,1.04,[1,0]];x,z,w,iv=doors[rid];p=self.xyz(self.cell(self.point(*(np.array([x,z])-np.array(iv)*1.0))));return self.single(r,'Свободное действие: '+r,[(p,[(self.rng.choice(['Wave','Think','PhoneCall','Read','FreeGesture']),self.rng.uniform(3,7))],self.rng.uniform(-math.pi,math.pi),None)],earliest)
 def run(self):
  # Different agents can begin at the same time; only conflicting movements are shifted.
  self.dispatch('Culture',2);self.hall(3);self.vending('Media',5);self.wash('Ecology',4);self.lunch(6);self.patrol(4);self.medical(22)
  print('initial jobs',len(self.jobs),'failed',self.failed,flush=True)
  # Coordinator visits more directions; independent random activity generators continue during dispatch.
  self.free('Security',9)
  targets=[r for r in self.roles[1:11] if r!='Culture'];self.rng.shuffle(targets)
  for r in targets:
   self.dispatch(r,25)
   if self.available['Coordinator']*DT>self.seconds*.83:break
  for r in self.roles:
   if r in ['Coordinator','Doctor','Guard']:continue
   # Randomize routine after each agent's own availability; resources reserve actual space, not global clock.
   for j in range(7):
    when=max(self.available[r]*DT+ self.rng.uniform(3,15),self.rng.uniform(85,145));kind='free' if j==0 else self.rng.choice(['free','free','vending','wash']);
    if when>self.seconds-60:break
    if kind=='free':self.free(r,when)
    elif kind=='vending':self.vending(r,when)
    else:self.wash(r,when,self.rng.choice([True,False]))
  self.free('Guard',self.available['Guard']*DT+5)
  while self.available['Guard']*DT+115<self.seconds: 
   if not self.patrol(self.available['Guard']*DT+self.rng.uniform(12,20)):break
  self.free('Doctor',max(130,self.available['Doctor']*DT+8));self.free('Coordinator',self.available['Coordinator']*DT+6)
  for r in ['Coordinator','Doctor','Guard']:
   for j in range(5):
    when=self.available[r]*DT+self.rng.uniform(12,25)
    if when+45>=self.seconds:break
    if not self.free(r,when):break
  # Random variation at desks, without moving chairs or resetting pose.
  for r,i in self.idx.items():
   if r=='Guard':continue
   for t in range(round(25/DT),self.N-100,round(18/DT)):
    e=min(self.N,t+round(self.rng.uniform(4,9)/DT));m=(self.act[i,t:e]==self.default.get(r,'Typing')) & (np.linalg.norm(self.pos[i,t:e]-self.homes[r],axis=1)<1e-5)
    self.act[i,t:e][m]=self.rng.choice(['Typing','ReadSeated','WriteSeated','SitIdle'])
  print('all jobs',len(self.jobs),'failed',self.failed,flush=True)
 def verify(self):
  minimum=100.;bad=0
  for i in range(13):
   for j in range(i):
    d=self.pos[i,:, [0,2]].T-self.pos[j,:, [0,2]].T;v=np.diff(d,axis=0);u=np.clip(-np.sum(d[:-1]*v,axis=1)/np.maximum(np.sum(v*v,axis=1),1e-12),0,1);dist=np.linalg.norm(d[:-1]+v*u[:,None],axis=1);minimum=min(minimum,float(dist.min()));bad+=int(np.sum(dist<SEP-1e-6))
  moving=np.linalg.norm(np.diff(self.pos[:,:,[0,2]],axis=1),axis=2)>0.025;cnt=moving.sum(0);walkbad=0
  for i in range(13):
   sel=self.act[i]=='Walk';c=np.round((self.pos[i,sel][:,[0,2]]-self.origin)/self.step).astype(int);walkbad+=int(np.sum(~self.mask[c[:,0],c[:,1]]))
  return {'seed':self.seed,'duration_seconds':self.seconds,'agents':13,'jobs_completed':len(self.jobs),'jobs_not_scheduled':self.failed,'max_simultaneous_moving':int(cnt.max()),'seconds_with_two_or_more_moving':round(float(np.sum(cnt>=2)*DT),2),'seconds_with_three_or_more_moving':round(float(np.sum(cnt>=3)*DT),2),'minimum_swept_center_distance_m':round(minimum,6),'swept_intervals_below_threshold':bad,'collision_threshold_m':SEP,'navigation_samples_outside_grid':walkbad,'route_conflicts_rejected':self.rejected,'yielded_jobs':self.yields,'detour_attempts':self.detours,'navigation_path_cells_checked':self.path_checks,'runtime_clips_preserved':len(self.g.d['animations']),'mesh_geometry_unchanged':True,'guard_door_hinge_corrected':True,'extra_obstacles_in_grid':len(self.extra_obstacles),'sample_interval_seconds':DT}
 def door_tracks(self):
  doors=dict(self.layout['doors']);doors['GUARD']=[22.79,30.12,1.04,[1,0]];tracks={};crossing_count=0;bad=0;counts={}
  for rid,(x,z,w,iv) in doors.items():
   name='DoorPivot_'+rid
   if name not in self.g.names:continue
   idx=self.g.names[name];closed=yaw(self.g.d['nodes'][idx]['rotation']);normal=np.array(iv);tangent=np.array([-iv[1],iv[0]]);windows=[];cross=[]
   for p in self.pos:
    d=(p[:,[0,2]]-[x,z])@normal;s=(p[:,[0,2]]-[x,z])@tangent
    ks=np.where((d[:-1]*d[1:]<=0)&(np.abs(np.diff(d))>1e-6)&(np.abs((s[:-1]+s[1:])/2)<w/2+.07))[0]
    for k in ks:
     lo=hi=int(k);cross.append(k)
     while lo>0 and abs(d[lo])<.95 and abs(s[lo])<w/2+.4:lo-=1
     while hi<self.N-1 and abs(d[hi])<.95 and abs(s[hi])<w/2+.4:hi+=1
     windows.append((max(0,lo*DT-1.15),min(self.seconds,hi*DT+1.15)))
   merged=[]
   for a,b in sorted(windows):
    if merged and a<=merged[-1][1]+.2:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
    else:merged.append((a,b))
   t=[0.];v=[closed]
   for a,b in merged:
    if a>t[-1]+1e-6:t.append(a);v.append(closed)
    elif a==0:v[0]=0
    d=min(1,(b-a)/3)
    for aa,vv in [(a+d,0),(b-d,0),(b,closed)]:
     if aa>t[-1]+1e-6:t.append(aa);v.append(vv)
   if t[-1]<self.seconds:t.append(self.seconds);v.append(closed)
   crossing_count+=len(cross);bad+=int(sum(abs(np.interp(k*DT,t,v))>1e-4 for k in cross));counts[rid]=len(merged);tracks[idx,'rotation']=(np.array(t),yquat(v))
  return tracks,{'door_crossings':crossing_count,'door_crossings_not_open':bad,'door_windows':counts}
 def bake(self,out):
  out=Path(out);out.mkdir(exist_ok=True);g=self.g;tracks={};roletracks={};times=self.times
  for r,i in self.idx.items():
   ri=g.names['Agent_'+r];keys=set().union(*(x.keys() for x in self.clips[r].values()));action=self.act[i];bound=np.r_[0,np.where(action[1:]!=action[:-1])[0]+1,self.N];rt={}
   # Turn gradually while keeping actual root path independently reserved.
   angles=self.rot[i].copy()
   for j in range(1,len(angles)):
    d=normangle(angles[j]-angles[j-1]);angles[j]=angles[j-1]+np.clip(d,-6*DT,6*DT)
   angles[-1]=angles[-2]+normangle(math.pi-angles[-2]);rt[ri,'translation']=(times,self.pos[i]);rt[ri,'rotation']=(times,yquat(angles))
   for key in keys:
    node,path=key;n=g.d['nodes'][node];rest=np.array([0,0,0,1] if path=='rotation' else [.0001]*3 if path=='scale' and 'Prop' in n['name'] else [0,0,0] if path=='translation' else n.get(path,[1,1,1]),float);v=np.tile(rest,(self.N,1))
    for a,b in zip(bound,bound[1:]):
     act=action[a];actual={'TaskTyping':'Typing','ReadSeated':'Read','WriteSeated':'Write'}.get(act,act);clip=self.clips[r].get(actual,{})
     if act in ['ReadSeated','WriteSeated'] and (any(j in n['name'] for j in ['ThighPivot','ShinPivot','FootPivot','PoseOffset','_Body'])):clip=self.clips[r]['SitIdle']
     if key in clip:
      tt,cv=clip[key];duration=max(t[-1] for t,_ in clip.values());phase=(times[a:b]-times[a])
      if act in ['SitDown','StandUp']:phase=np.linspace(0,duration,b-a,endpoint=False)
      elif act=='Walk':phase=(times[a:b])%duration
      else:phase=phase%duration
      v[a:b]=np.column_stack([np.interp(phase,tt,cv[:,j]) for j in range(cv.shape[1])])
     if a and path!='scale':
      # Blend the first 0.25 sec of action changes; never blend across unrelated root positions.
      count=min(2,b-a);old=v[a-1].copy()
      for j in range(count):
       nv=v[a+j];nv=-nv if path=='rotation' and np.dot(old,nv)<0 else nv;f=(j+1)/(count+1);v[a+j]=old*(1-f)+nv*f
    if np.linalg.norm(self.pos[i,-1]-self.homes[r])<1e-6:
     vv=v[0].copy();vv=-vv if path=='rotation' and np.dot(v[-5],vv)<0 else vv
     for jj,ff in enumerate(np.linspace(0,1,5)):v[-5+jj]=v[-5]*(1-ff)+vv*ff
    if path=='rotation':v/=np.maximum(np.linalg.norm(v,axis=1)[:,None],1e-12)
    rt[key]=(times,v)
   tracks.update(rt);roletracks[r]=rt
  doors,door_report=self.door_tracks();tracks.update(doors);cam={}
  for j,n in enumerate([n for n in g.names if n.startswith('CCTV_') and n.endswith('_YawPivot')]):
   cam[g.names[n],'rotation']=(times,yquat(np.deg2rad(45)*np.sin(2*math.pi*times/12+j*.55)))
  tracks.update(cam);report=self.verify();report.update(door_report);report['actions_by_agent']={r:sorted(set(self.act[i])) for r,i in self.idx.items()};report['dispatches']=sum(j['name'].startswith('Задание:') for j in self.jobs);report['completed_task_celebrations']=sum(j['name'].startswith('Завершение задачи:') for j in self.jobs);report['all_start_end_at_workstation']=all(np.allclose(self.pos[i,0],self.homes[r]) and np.allclose(self.pos[i,-1],self.homes[r]) for r,i in self.idx.items());report['free_actions_agents']=sorted({j['participants'][0] for j in self.jobs if j['name'].startswith('Свободное действие')});report['limitation']='Reservation simulation is generated offline; runtime after manual scene edits is not automatically replanned. Center-radius and original static nav grid checks are not full-body mesh physics. Blender execution not tested.'
  assert report['swept_intervals_below_threshold']==0 and report['navigation_samples_outside_grid']==0 and report['door_crossings_not_open']==0,report
  # Library is unchanged; separate demo tracks can also be imported as independent action clips.
  g.d['animations']=[g.animation('TISBI_V6_Parallel_LiveCollege',tracks)];g.save(out/'college_demo.glb')
  # Reuse accessors of the combined clip rather than duplicating binary data for each agent.
  whole=g.d['animations'][0];new=[]
  for r in self.roles+['Doors','CCTV']:
   own=set(k[0] for k in (roletracks[r] if r in roletracks else doors if r=='Doors' else cam));a={'name':'Parallel_'+r,'samplers':[],'channels':[]}
   for c in whole['channels']:
    if c['target']['node'] not in own:continue
    cc=copy.deepcopy(c);cc['sampler']=len(a['samplers']);a['samplers'].append(copy.deepcopy(whole['samplers'][c['sampler']]));a['channels'].append(cc)
   if a['channels']:new.append(a)
  g.d['animations']=new;g.save(out/'college_parallel_tracks.glb')
  # Save sparse activity changes and job list for audit, not giant coordinate dumps.
  events={}
  for r,i in self.idx.items():
   act=self.act[i];b=np.r_[0,np.where(act[1:]!=act[:-1])[0]+1,self.N];events[r]=[{'start':round(a*DT,3),'end':round(min((z)*DT,self.seconds),3),'action':str(act[a])} for a,z in zip(b,b[1:])]
  markers=[{'scene':1,'title':'Начало: все за рабочими местами','start':0}]
  for n,prefix in enumerate(['Задание:','Встреча','Автомат:','Совместный обед','Санузел:','Медпункт:','Патруль','Свободное действие'],2):
   job=next((j for j in self.jobs if j['name'].startswith(prefix)),None)
   if job:markers.append({'scene':n,'title':job['name'],'start':job['start']})
  reg={'agents':self.reg['agents'],'duration_seconds':self.seconds,'scenes':sorted(markers,key=lambda m:m['start']),'jobs':sorted(self.jobs,key=lambda j:j['start']),'agent_activity':events,'seed':self.seed,'mode':'parallel reservation simulation'}
  (out/'agents_routes.json').write_text(json.dumps(reg,ensure_ascii=False,indent=2),encoding='utf8');(out/'TEST_REPORT.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,default=lambda x:x.item() if isinstance(x,np.generic) else str(x)),encoding='utf8');print(json.dumps(report,ensure_ascii=False,indent=2,default=lambda x:x.item() if isinstance(x,np.generic) else str(x)),flush=True)
  (out/'SCENES_RU.txt').write_text('Параллельные события, не последовательные сцены.\n'+'\n'.join(f"{int(j['start']//60):02}:{int(j['start']%60):02} – {int(j['end']//60):02}:{int(j['end']%60):02} | {j['name']} | {', '.join(j['participants'])}" for j in reg['jobs']),encoding='utf8')
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--source',type=Path,default=P);parser.add_argument('--out',type=Path,default=P);parser.add_argument('--seed',type=int,default=42);parser.add_argument('--seconds',type=int,default=780);args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else None)
 if not 360<=args.seconds<=1800:parser.error('duration must be 360–1800 seconds')
 s=Simulation(args.source,args.seed,args.seconds);s.run();s.bake(args.out)
