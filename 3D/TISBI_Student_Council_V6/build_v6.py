# -*- coding: utf-8 -*-
"""V6 geometry update for all three V5 GLBs. Keeps animation accessors and target IDs intact."""
import sys, json, math, copy, re
from pathlib import Path
import numpy as np
from build_parallel import GLB
P=Path(__file__).resolve().parent
I=np.eye(4)
def matrix(n):
 if 'matrix' in n:return np.array(n['matrix']).reshape(4,4).T
 m=I.copy();m[:3,3]=n.get('translation',[0,0,0]);m[:3,:3]=np.diag(n.get('scale',[1,1,1]));return m
def setmat(n,m):
 for k in ('translation','rotation','scale'):n.pop(k,None)
 n['matrix']=m.T.flatten().tolist()
def ry(a):
 c,s=math.cos(a),math.sin(a);return np.array([[c,0,s,0],[0,1,0,0],[-s,0,c,0],[0,0,0,1.]])
def trans(p):m=I.copy();m[:3,3]=p;return m
def bounds(g,n):
 if 'mesh' not in n:return None
 p=[];m=matrix(n)
 for pr in g.d['meshes'][n['mesh']]['primitives']:
  a=g.d['accessors'][pr['attributes']['POSITION']];p.extend(np.array(np.meshgrid(*zip(a['min'],a['max']))).T.reshape(-1,3))
 p=np.asarray(p)@m[:3,:3].T+m[:3,3];return p.min(0),p.max(0)
def distance(p,lo,hi):return float(np.linalg.norm(np.maximum(np.maximum(lo-p,p-hi),0)))
def inside(p,poly):
 x,z=p;ok=False
 for a,b in zip(poly,poly[1:]+poly[:1]):
  if (a[1]>z)!=(b[1]>z) and x<(b[0]-a[0])*(z-a[1])/(b[1]-a[1])+a[0]:ok=not ok
 return ok
def corridor(p,L):return inside(p,L['outline']) and not any(inside(p,q) for q in L['rooms'].values()) and not (22.725<p[0]<24.615 and 27.935<p[1]<31.165)
def material(g,name,color,metal=0):
 i=len(g.d['materials']);g.d['materials'].append({'name':name,'pbrMetallicRoughness':{'baseColorFactor':[*color,1.],'metallicFactor':metal,'roughnessFactor':.66}});return i
def cube_factory(g):
 # Unit cube, explicitly wound and flat-shaded, no index accessor needed.
 v=[];norm=[]
 for axis in range(3):
  for s in (-1,1):
   a=(axis+1)%3;b=(axis+2)%3;n=np.zeros(3);n[axis]=s;pts=[]
   for u,w in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]:
    p=np.zeros(3);p[axis]=s*.5;p[a]=u;p[b]=w;pts.append(p)
   for k in ([0,1,2,0,2,3] if s==1 else [0,2,1,0,3,2]):v.append(pts[k]);norm.append(n)
 pos=g.addacc(v);nor=g.addacc(norm);cache={}
 def box(name,center,dimensions,mat):
  if mat not in cache:
   cache[mat]=len(g.d['meshes']);g.d['meshes'].append({'name':'V6_UnitBox_'+str(mat),'primitives':[{'attributes':{'POSITION':pos,'NORMAL':nor},'material':mat,'mode':4}]})
  i=len(g.d['nodes']);g.d['nodes'].append({'name':name,'mesh':cache[mat],'translation':list(map(float,center)),'scale':list(map(float,dimensions))});g.d['nodes'][0]['children'].append(i);return i
 return box

def patch(src,dst,L):
 g=GLB(src);ns=g.d['nodes'];root=ns[0];old_count=len(ns);old_anims=copy.deepcopy(g.d['animations']);old_buffer=bytes(g.buf)
 # All solid wall components at camera height; a conservative AABB for slanted walls.
 walls=[];candidate=[]
 for i in root['children']:
  n=ns[i];name=n.get('name','');b=bounds(g,n) if name.startswith(('ARCH_Wall_','GUARD_Wall','GUARD_Window','GUARD_DoorHeader')) else None
  if b is None:continue
  lo,hi=b
  if hi[1]>=2.07 and lo[1]<=2.46:walls.append((name,lo,hi))
  d=hi-lo
  if (re.search(r'_(body\d+|last)$',name) or name.startswith('GUARD_Wall')) and d[1]>=2.25 and min(d[0],d[2])<.20 and max(d[0],d[2])>.65:candidate.append((name,lo,hi))
 # Mount on the actual wall surface, orient +Z toward the free corridor, and extend bracket.
 cams=[]
 for j in range(1,9):
  pre=f'CCTV_{j:02}_V4_';pi=g.names[pre+'YawPivot'];plate=g.names[pre+'WallPlate'];base=matrix(ns[plate])[:3,3].copy();choices=[]
  for name,lo,hi in candidate:
   axis=0 if hi[0]-lo[0]<hi[2]-lo[2] else 2;tan=2-axis
   for sign in [-1,1]:
    face=(hi if sign>0 else lo)[axis];normal=np.zeros(3);normal[axis]=sign
    for off in [0,-.22,.22,-.5,.5,-.85,.85,-1.2,1.2]:
     b=base.copy();b[axis]=face;b[tan]=np.clip(base[tan]+off,lo[tan]+.24,hi[tan]-.24);b[1]=min(2.34,hi[1]-.11)
     if not corridor((b+normal*.48)[[0,2]],L):continue
     pivot=b+normal*.43+np.array([0,-.11,0]);p=pivot[[0,2]]
     # entire swept camera fits inside radius .33 from pivot (mesh corner upper bound .325)
     gap=min(distance(p,l[[0,2]],h[[0,2]]) for _,l,h in walls if h[1]>=pivot[1]-.065 and l[1]<=pivot[1]+.175)-.33
     if gap<.055:continue
     if any(np.linalg.norm(p-np.array(c['pivot'])[[0,2]])<1 for c in cams):continue
     choices.append((np.linalg.norm(b-base),name,b,normal,pivot,gap))
  assert choices,pre
  _,wall,b,n,pivot,gap=min(choices,key=lambda x:x[0]);angle=math.atan2(n[0],n[2]);rot=ry(angle)
  # Keep original fixed geometry but put it in the new mounting basis. Extend bracket only in local z.
  for suffix in ['WallPlate','Bracket','SwivelBase']:
   ob=ns[g.names[pre+suffix]];m=matrix(ob);rel=m[:3,3]-base
   if suffix=='WallPlate':rel[2]=.032
   elif suffix=='Bracket':
    rel[2]=.231
    # Map original rod axis to the longer angled support without widening its radius.
    a=np.array([0,-.15,.13]);v=np.array([0,-.15,.398]);u=a/np.linalg.norm(a);ang=math.atan2(v[2],v[1])-math.atan2(a[2],a[1]);ca,sa=math.cos(ang),math.sin(ang);rx=np.array([[1,0,0],[0,ca,-sa],[0,sa,ca]]);m[:3,:3]=rx@(np.eye(3)+(np.linalg.norm(v)/np.linalg.norm(a)-1)*np.outer(u,u))@m[:3,:3]
   else:rel[2]=.43
   m[:3,3]=rel;setmat(ob,trans(b)@rot@m)
  # Add parent bearing with fixed yaw; all old pivot animation channels unchanged.
  parent=len(ns);ns.append({'name':f'CCTV_{j:02}_V6_WallBearing','translation':pivot.tolist(),'rotation':[0,math.sin(angle/2),0,math.cos(angle/2)],'children':[pi]});root['children'].remove(pi);root['children'].append(parent);ns[pi]['translation']=[0,0,0]
  cams.append({'camera':j,'wall':wall,'pivot':pivot.tolist(),'clearance_m':round(gap,4),'axis_yaw_deg':round(math.degrees(angle),1)})
 box=cube_factory(g);trim=material(g,'V6 | satin door surround',(.73,.78,.82));skirt=material(g,'V6 | corridor skirting',(.34,.44,.52));closer=material(g,'V6 | anodized door closer',(.46,.51,.56),.35)
 doorlist=dict(L['doors']);doorlist['GUARD']=[22.79,30.12,1.04,[1,0]];doors=[]
 for rid,(x,z,w,iv) in doorlist.items():
  iv=np.asarray(iv);axis=0 if iv[0] else 2;tan=2-axis;center=np.array([x,0,z]);head=next((n for n in ns[:old_count] if n.get('name','').endswith('DoorHead_'+rid)),None)
  if rid=='GUARD':head=ns[g.names['GUARD_DoorHeader']]
  assert head is not None,rid
  lo,hi=bounds(g,head);top=2.30 if rid=='GUARD' else 2.45;cap=.055 if rid!='GUARD' else 0
  # Match adjacent wall material, not the wooden leaf or header frame.
  if rid=='GUARD':body=ns[g.names['GUARD_WallWestEnd']]
  else:
   prefix=head['name'].split('_DoorHead_')[0];body=next(n for n in ns[:old_count] if n['name'].startswith(prefix+'_') and re.search(r'_(body\d+|last)$',n['name']))
  mat=g.d['meshes'][body['mesh']]['primitives'][0]['material'];blo,bhi=bounds(g,body);thick=(bhi-blo)[axis]
  def piece(name,y,height,length,thickness,offset=0,t=0,ma=mat):
   p=center.copy();p[1]=y;p[axis]+=offset;p[tan]+=t;d=np.zeros(3);d[1]=height;d[axis]=thickness;d[tan]=length;box('ARCH_Wall_V6_'+rid+'_'+name,p,d,ma)
  if top-hi[1]>.01:piece('LintelFill',(top+hi[1])/2,top-hi[1],w,thick)
  if cap:
   capnode=next(n for n in ns[:old_count] if n['name'].startswith(prefix+'_') and re.search(r'_(cap\d+|lastcap)$',n['name']))
   capmat=g.d['meshes'][capnode['mesh']]['primitives'][0]['material'];piece('ContinuousCap',top+cap/2,cap,w,thick+.02,ma=capmat)
  # trim on both faces, above the leaf and at the outside edges of the original jambs.
  for side in [-1,1]:
   d=(hi-lo)[axis]/2+.009
   piece('HeaderTrim'+str(side),2.15 if rid!='GUARD' else 2.11,.060,w,.018,side*d,ma=trim)
   for e in [-1,1]:piece('JambTrim'+str(side)+'_'+str(e),1.065,2.13,.035,.018,side*d,e*(w/2-.0175),trim)
   if rid!='ENTRANCE':piece('CloserHousing'+str(side),2.225 if rid!='GUARD' else 2.18,.045,.20,.034,side*(thick/2+.017),ma=closer)
  doors.append(rid)
 # Corridor skirting on selected solid wall sections only; thin surface applique, never in door openings.
 basecount=0
 for name,lo,hi in candidate:
  if lo[1]>.01:continue
  axis=0 if hi[0]-lo[0]<hi[2]-lo[2] else 2;tan=2-axis
  for side in [-1,1]:
   c=(lo+hi)/2;c[1]=.047;c[axis]=(hi if side>0 else lo)[axis]+side*.007;p=c[[0,2]].copy();p[0 if axis==0 else 1]+=side*.08
   if not corridor(p,L):continue
   d=hi-lo;d[axis]=.014;d[1]=.094;d[tan]-=.025
   box('ARCH_Wall_V6_Skirting_'+str(basecount),c,d,skirt);basecount+=1
 # Conservative full-angle sweep vs all wall meshes, including V6 additions.
 newwalls=[]
 for ob in ns[old_count:]:
  if ob.get('name','').startswith('ARCH_Wall_V6_'):
   lo,hi=bounds(g,ob);newwalls.append((ob['name'],lo,hi))
 for c in cams:
  p=np.array(c['pivot']);gap=min(distance(p[[0,2]],l[[0,2]],h[[0,2]]) for _,l,h in walls+newwalls if h[1]>=p[1]-.065 and l[1]<=p[1]+.175)-.33
  assert gap>=.045,(c,gap);c['clearance_m_including_v6_trim']=round(gap,4)
 # Ensure red indicator remains emissive.
 for n in ns:
  if n.get('name','').startswith('CCTV_') and n['name'].endswith('_RedLED') and 'mesh' in n:
   mi=g.d['meshes'][n['mesh']]['primitives'][0]['material'];g.d['materials'][mi]['emissiveFactor']=[1.,.012,.008]
 assert g.d['animations']==old_anims and bytes(g.buf[:len(old_buffer)])==old_buffer
 g.save(dst);return {'file':dst.name,'animation_count':len(old_anims),'all_animation_channels_and_original_binary_unchanged':True,'camera_mounts':cams,'door_openings':doors,'skirting_pieces':basecount,'nodes_added':len(ns)-old_count}
if __name__=='__main__':
 src=Path(sys.argv[1]) if len(sys.argv)>1 else P.parent/'TISBI_COUNCIL_V5';L=json.loads((src/'layout.json').read_text());reports=[]
 for f in ['college_runtime.glb','college_demo.glb','college_parallel_tracks.glb']:
  reports.append(patch(src/f,P/f,L));print(f,reports[-1]['camera_mounts'],flush=True)
 (P/'V6_GEOMETRY_REPORT.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2))
