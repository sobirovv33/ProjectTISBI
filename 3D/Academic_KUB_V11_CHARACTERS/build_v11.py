from pathlib import Path
import copy, json, struct, sys, math
import numpy as np
import trimesh as tm
P=Path(__file__).resolve().parent
SRC=Path(sys.argv[1]) if len(sys.argv)>1 else P.parent/'TISBI_V10'
# GLB routines, preserve all existing animation indices and binary samples.
def readglb(path):
 b=Path(path).read_bytes(); assert b[:4]==b'glTF'; l=struct.unpack_from('<I',b,12)[0]; j=json.loads(b[20:20+l]); pos=20+l; bl=struct.unpack_from('<I',b,pos)[0]; return j,b[pos+8:pos+8+bl]
def writeglb(path,j,b):
 j['buffers'][0]['byteLength']=len(b); a=json.dumps(j,separators=(',',':'),ensure_ascii=False).encode(); a+=b' '*(-len(a)%4); b+=b'\0'*(-len(b)%4)
 Path(path).write_bytes(struct.pack('<4sII',b'glTF',2,28+len(a)+len(b))+struct.pack('<I4s',len(a),b'JSON')+a+struct.pack('<I4s',len(b),b'BIN\0')+b)

def merge(j,b,k,c):
 # Append without changing any pre-existing accessor, node or animation index.
 offsets={q:len(j.get(q,[])) for q in ['nodes','meshes','accessors','bufferViews','materials','textures','images','samplers']}; pad=-len(b)%4; bo=len(b)+pad
 k=copy.deepcopy(k)
 for v in k.get('bufferViews',[]):v['byteOffset']=v.get('byteOffset',0)+bo
 for a in k.get('accessors',[]):
  if 'bufferView' in a:a['bufferView']+=offsets['bufferViews']
 for im in k.get('images',[]):
  if 'bufferView' in im:im['bufferView']+=offsets['bufferViews']
 for t in k.get('textures',[]):
  if 'source' in t:t['source']+=offsets['images']
  if 'sampler' in t:t['sampler']+=offsets['samplers']
 for m in k.get('materials',[]):
  for d in [m,m.get('pbrMetallicRoughness',{})]:
   for key,v in d.items():
    if key.endswith('Texture') and isinstance(v,dict) and 'index' in v:v['index']+=offsets['textures']
 for m in k.get('meshes',[]):
  for p in m['primitives']:
   p['attributes']={key:v+offsets['accessors'] for key,v in p['attributes'].items()}
   if 'indices' in p:p['indices']+=offsets['accessors']
   if 'material' in p:p['material']+=offsets['materials']
 for n in k.get('nodes',[]):
  if 'mesh' in n:n['mesh']+=offsets['meshes']
  if 'children' in n:n['children']=[v+offsets['nodes'] for v in n['children']]
 for q in offsets:j.setdefault(q,[]).extend(k.get(q,[]))
 j['nodes'][0]['children'].extend(i+offsets['nodes'] for i in k['scenes'][k.get('scene',0)]['nodes'])
 return j,b+b'\0'*pad+c

roles={
 'Coordinator':dict(shirt=(39,75,110),accent=(238,245,247),pants=(34,52,72),hair=(62,39,30),skin=(233,171,132),head=(.245,.315,.220),body=(.245,.175),style='suit'),
 'Methodist':dict(shirt=(107,142,112),accent=(248,232,205),pants=(63,72,78),hair=(144,71,40),skin=(242,187,155),head=(.225,.325,.213),body=(.218,.165),style='blouse'),
 'Planner':dict(shirt=(42,147,150),accent=(25,90,97),pants=(50,65,86),hair=(38,30,28),skin=(190,132,96),head=(.233,.300,.216),body=(.223,.174),style='hoodie'),
 'Curator':dict(shirt=(190,111,93),accent=(249,228,191),pants=(66,79,116),hair=(91,54,33),skin=(232,169,131),head=(.248,.298,.224),body=(.223,.169),style='cardigan'),
 'Reviewer':dict(shirt=(62,68,81),accent=(220,224,222),pants=(47,52,63),hair=(101,100,100),skin=(216,157,117),head=(.265,.318,.235),body=(.265,.196),style='vest')}

def mat(n,c,rough=.68):return tm.visual.material.PBRMaterial(name=n,baseColorFactor=[*c,255],roughnessFactor=rough,metallicFactor=0)

def make_agents(j):
 s=tm.Scene(); by={n.get('name'):i for i,n in enumerate(j['nodes'])}; parents={c:i for i,n in enumerate(j['nodes']) for c in n.get('children',[])}
 group_map={}; old_leaves=[]
 for role,cfg in roles.items():
  root='Agent_'+role; r=by[root]; q=j['nodes'][by[root+'_Body']]['translation'][1]/.63
  keys=['Body','HeadPivot','UpperArmL','UpperArmR','ForearmPivotL','ForearmPivotR','ThighPivotL','ThighPivotR','ShinPivotL','ShinPivotR','FootPivotL','FootPivotR']
  piv={}
  for key in keys:
   idx=by[root+'_'+key]; pos=np.zeros(3); k=idx
   while k!=r:pos+=np.array(j['nodes'][k].get('translation',[0,0,0]));k=parents[k]
   piv[key]=pos; group=root+'_V11_'+key;group_map[group]=idx;s.graph.update(frame_to=group,frame_from=s.graph.base_frame,matrix=np.eye(4))
   for ch in j['nodes'][idx].get('children',[]):
    if 'mesh' in j['nodes'][ch]:old_leaves.append((idx,ch))
  colors={k:mat(role+'_'+k,cfg[k]) for k in ['shirt','accent','pants','hair','skin']}
  colors.update({k:mat(role+'_'+k,c) for k,c in {'black':(24,24,27),'shoe':(45,38,35),'white':(252,247,232),'lip':(144,68,62),'gold':(208,168,88),'screen':(54,116,151),'blush':(218,132,113)}.items()})
  def add(n,m,pivot,c):
   m.apply_scale(q);m.apply_translation(-piv[pivot]);m.visual=tm.visual.TextureVisuals(material=colors[c]); name=root+'_V11_'+n;s.add_geometry(m,node_name=name,geom_name=name,parent_node_name=root+'_V11_'+pivot)
  def ell(n,p,d,pivot,c,sub=2):
   m=tm.creation.icosphere(subdivisions=sub);m.apply_scale(d);m.apply_translation(p);add(n,m,pivot,c)
  def box(n,p,d,pivot,c):
   # rounded cuboid using convex hull of low-poly spheres at corners
   d=np.array(d); rr=min(d)*.22;u=tm.creation.icosphere(subdivisions=1).vertices*rr;a=d/2-rr
   m=tm.convex.convex_hull(np.concatenate([u+a*np.array([i,k,l]) for i in [-1,1] for k in [-1,1] for l in [-1,1]]));m.apply_translation(p);add(n,m,pivot,c)
  def rod(n,a,b,r,pivot,c,sections=10):
   a,b=np.array(a),np.array(b);v=b-a;m=tm.creation.cylinder(radius=r,height=np.linalg.norm(v),sections=sections);m.apply_transform(tm.geometry.align_vectors([0,0,1],v));m.apply_translation((a+b)/2);add(n,m,pivot,c)
  def curve(n,pts,r,pivot,c):
   meshes=[]
   for a,b in zip(pts[:-1],pts[1:]):
    a,b=np.array(a),np.array(b);v=b-a;m=tm.creation.cylinder(radius=r,height=np.linalg.norm(v),sections=8);m.apply_transform(tm.geometry.align_vectors([0,0,1],v));m.apply_translation((a+b)/2);meshes.append(m)
   add(n,tm.util.concatenate(meshes),pivot,c)
  def rings(n,center,profile,pivot,c,N=24,power=1):
   v=[];f=[]
   for y,rx,rz in profile:
    for a in np.arange(N)*2*np.pi/N:
     sn,cs=np.sin(a),np.cos(a);v.append([center[0]+rx*np.sign(sn)*abs(sn)**power,center[1]+y,center[2]+rz*np.sign(cs)*abs(cs)**power])
   for i in range(len(profile)-1):
    for k in range(N):
     a=i*N+k;b=i*N+(k+1)%N;d=a+N;e=b+N;f.extend([(a,b,e),(a,e,d)])
   f.extend([(0,k+1,k) for k in range(1,N-1)]);a=(len(profile)-1)*N;f.extend([(a,a+k,a+k+1) for k in range(1,N-1)])
   m=tm.Trimesh(v,f,process=True);m.fix_normals();add(n,m,pivot,c)
  def patch(n,points,pivot,c):
   m=tm.Trimesh(vertices=points,faces=[[0,i,i+1] for i in range(1,len(points)-1)],process=False)
   # Densely conform fabric appliques to the curved torso, avoid clipping/z-fighting.
   for _ in range(3):m=m.subdivide()
   v=m.vertices.copy(); pr=np.array(torso_profile); xx=np.interp(v[:,1],pr[:,0],pr[:,1]); zz=np.interp(v[:,1],pr[:,0],pr[:,2]); u=np.clip(np.abs(v[:,0])/xx,0,.985); layer=.007 if n=='ShirtFront' else .018 if n.startswith(('Lapel','Collar')) else .028
   v[:,2]=zz*np.power(np.maximum(0,1-u**(2/.83)),.83/2)+layer;m.vertices=v;add(n,m,pivot,c)
  # Torso is cut differently per profession. Same joint hierarchy and feet level.
  bw,bd=cfg['body']; style=cfg['style']; waist={'suit':.84,'blouse':.74,'hoodie':.94,'cardigan':.77,'vest':.95}[style]
  torso_profile=[(.64,bw*waist,bd*.8),(.70,bw*waist,bd*.95),(.86,bw*waist,bd),(1.04,bw,bd),(1.18,bw*.99,bd*.86),(1.25,bw*.63,bd*.68),(1.29,.105,.105)]
  rings('TailoredTorso',(0,0,0),torso_profile,'Body','shirt',24,.83)
  ell('Pelvis',(0,.59,0),(.202,.15,.145),'Body','pants',1)
  rod('Neck',(0,1.23,0),(0,1.43,0),.09,'Body','skin')
  # Clothing silhouette details - actual modeled lapels, collar, pockets, seams.
  if style in ('suit','vest','cardigan','blouse'):
   patch('ShirtFront',[(-.115,1.27,.105),(.115,1.27,.105),(.11,1.06,bd+.012),(.07,.71,bd+.015),(-.07,.71,bd+.015),(-.11,1.06,bd+.012)],'Body','accent')
   if style in ('suit','vest'):
    for k in [-1,1]:patch('Lapel'+str(k),[(k*.12,1.28,.11),(k*.20,1.16,bd*.84),(k*.12,1.09,bd+.022),(k*.035,.93,bd+.026),(k*.07,1.19,bd+.021)],'Body','shirt')
    patch('Tie',[(-.035,1.22,.145),(.035,1.22,.145),(.02,1.13,bd+.025),(.047,.89,bd+.035),(0,.84,bd+.035),(-.047,.89,bd+.035),(-.02,1.13,bd+.025)],'Body','black' if style=='vest' else 'screen')
   elif style=='blouse':
    for k in [-1,1]:patch('Collar'+str(k),[(0,1.25,.14),(k*.11,1.27,.115),(k*.095,1.12,bd+.018),(0,1.19,bd+.018)],'Body','white')
   else:
    for k in [-1,1]:curve('CardiganEdge'+str(k),[(k*.10,1.24,.13),(k*.09,1.07,bd+.012),(k*.075,.72,bd+.015)],.014,'Body','accent')
   for h in [.77,.86,.95]:ell('Button'+str(h),(0,h,bd+.022),(.014,.014,.009),'Body','gold' if style=='vest' else 'black',1)
  else:
   ell('HoodBack',(0,1.21,-.12),(.18,.14,.115),'Body','accent')
   for k in [-1,1]:curve('Drawstring'+str(k),[(k*.075,1.21,.135),(k*.09,1.08,bd+.02),(k*.085,1.00,bd+.02)],.008,'Body','white')
   box('KangarooPocket',(0,.80,bd-.008),(.25,.15,.055),'Body','accent')
  if style in ('suit','vest'):box('Pocket',(bw*.53,1.08,bd*.91),(.10,.035,.025),'Body','accent')
  # Head varies in shape, not only material. Superellipse profile with modeled jaw.
  rx,ry,rz=cfg['head']; cy=1.61
  profile=[(-ry,.025,.035),(-ry*.86,rx*.52,rz*.57),(-ry*.58,rx*.82,rz*.84),(-ry*.20,rx,rz),(.10*ry,rx*.99,rz*.99),(.44*ry,rx*.92,rz*.94),(.75*ry,rx*.73,rz*.78),(.94*ry,rx*.39,rz*.44),(ry,.025,.025)]
  rings('Face',(0,cy,0),profile,'HeadPivot','skin',28,.88 if style in ('suit','vest') else .99)
  eyeY=cy+.025; eyeX=rx*.40; eyeZ=rz*.945
  for k in [-1,1]:
   ell('Ear'+str(k),(k*rx*.99,cy-.03,-.005),(.061,.095,.058),'HeadPivot','skin')
   ell('EarInner'+str(k),(k*rx*1.10,cy-.03,.025),(.018,.046,.024),'HeadPivot','blush',1)
   ell('Eye'+str(k),(k*eyeX,eyeY,eyeZ),(.035 if style=='vest' else .041,.050,.021),'HeadPivot','black')
   ell('Glint'+str(k),(k*eyeX-.008,eyeY+.015,eyeZ+.018),(.010,.012,.006),'HeadPivot','white',1)
   brow=eyeY+.082
   curve('Brow'+str(k),[(k*(eyeX-.039),brow,eyeZ-.006),(k*eyeX,brow+.012,eyeZ-.012),(k*(eyeX+.040),brow+.002,eyeZ-.028)],.013 if style=='vest' else .009,'HeadPivot','hair')
   if style in ('blouse','cardigan'):ell('Cheek'+str(k),(k*rx*.64,cy-.075,rz*.82),(.042,.025,.012),'HeadPivot','blush',1)
  ell('Nose',(0,cy-.043,rz*.98),(.046 if style!='vest' else .059,.067,.045),'HeadPivot','skin')
  my=cy-.145; mz=rz*.87
  curve('Smile',[(-.072,my+.017,mz-.005),(-.035,my,mz+.010),(0,my-.008,mz+.015),(.035,my,mz+.010),(.072,my+.017,mz-.005)],.012,'HeadPivot','lip')
  # Hair cap: variable hairline, sculpted side/back coverage, unique silhouettes.
  hairN=32; rows=8; v=[]; f=[]
  for ri in range(rows+1):
   u=(ri+.08)/(rows+.08)
   for a in np.arange(hairN)*2*np.pi/hairN:
    front=np.cos(a); side=abs(np.sin(a));
    if style=='blouse': end=1.32+.79*(1-front)/2
    elif style=='cardigan':end=1.18+1.20*(1-front)/2
    elif style=='hoodie':end=1.15+.68*(1-front)/2
    elif style=='vest':end=1.02+1.0*(1-front)/2
    else:end=1.15+.82*(1-front)/2+.12*np.sin(a)
    t=u*end; v.append([rx*1.17*np.sin(t)*np.sin(a),cy+.025+(ry*1.11)*np.cos(t),rz*1.17*np.sin(t)*np.cos(a)-.004])
  for i in range(rows):
   for k in range(hairN):a=i*hairN+k;b=i*hairN+(k+1)%hairN;f.extend([(a,b,b+hairN),(a,b+hairN,a+hairN)])
  f.extend([(0,k+1,k) for k in range(1,hairN-1)]);m=tm.Trimesh(v,f,process=False);m.fix_normals();add('SculptedHair',m,'HeadPivot','hair')
  if style=='suit':
   for i in range(3):ell('SideSweep'+str(i),(-.06+i*.068,cy+ry*.82-i*.017,.095),(.15,.083,.115),'HeadPivot','hair',2)
  elif style=='blouse':
   ell('Bun',(0,cy+.16,-.235),(.145,.15,.13),'HeadPivot','hair');ell('PartedFringe',(-.10,cy+.205,.115),(.14,.09,.105),'HeadPivot','hair')
   for k in [-1,1]:ell('Earring'+str(k),(k*rx*1.08,cy-.105,.036),(.019,.023,.017),'HeadPivot','gold',1)
  elif style=='hoodie':
   for i in range(5):ell('TexturedQuiff'+str(i),(-.13+i*.063,cy+ry*.91+(.035 if i%2 else 0),.075),(.075,.084,.105),'HeadPivot','hair',1)
   curve('Headband',[(-rx*1.11,cy+.06,-.035),(-rx*.96,cy+.24,-.03),(0,cy+ry+.07,-.025),(rx*.96,cy+.24,-.03),(rx*1.11,cy+.06,-.035)],.018,'HeadPivot','black')
   ell('HeadsetCup',(rx*1.14,cy-.015,0),(.057,.096,.078),'HeadPivot','black');curve('Microphone',[(rx*1.13,cy-.055,.04),(rx*.8,cy-.12,.17),(.105,cy-.13,rz+.045)],.012,'HeadPivot','black')
  elif style=='cardigan':
   ell('BackHair',(0,cy-.19,-.16),(.235,.33,.13),'HeadPivot','hair')
   for k in [-1,1]:ell('SideLock'+str(k),(k*.196,cy-.12,-.045),(.082,.255,.11),'HeadPivot','hair')
   ell('SidePart',(.095,cy+.21,.105),(.16,.09,.12),'HeadPivot','hair')
  else:
   ell('Beard',(0,cy-.20,.119),(.19,.115,.111),'HeadPivot','hair');curve('BeardSmile',[(-.055,cy-.168,.22),(0,cy-.186,.236),(.055,cy-.168,.22)],.012,'HeadPivot','lip')
   for k in [-1,1]:ell('Temple'+str(k),(k*rx*.88,cy+.14,.01),(.051,.14,.15),'HeadPivot','hair',1)
  if style in ('blouse','vest'):
   for k in [-1,1]:
    pts=[(k*eyeX+.064*np.cos(a),eyeY+.057*np.sin(a),eyeZ+.032) for a in np.linspace(0,2*np.pi,17)]
    curve('Glasses'+str(k),pts,.009,'HeadPivot','black');curve('GlassesArm'+str(k),[(k*(eyeX+.065),eyeY,eyeZ+.03),(k*rx*1.04,eyeY,-.01)],.008,'HeadPivot','black')
   rod('GlassesBridge',(-eyeX+.064,eyeY+.01,eyeZ+.032),(eyeX-.064,eyeY+.01,eyeZ+.032),.008,'HeadPivot','black')
  # Limbs use real joint origins (normalized from existing animation rig).
  for side,k in [('L',-1),('R',1)]:
   sh=piv['UpperArm'+side]/q;el=piv['ForearmPivot'+side]/q;hip=piv['ThighPivot'+side]/q;kn=piv['ShinPivot'+side]/q;ank=piv['FootPivot'+side]/q
   wr=el+np.array([k*.019,-.20,.018]); armR=.087 if style=='vest' else .078 if style in ('blouse','cardigan') else .083
   rod('UpperSleeve'+side,sh,el,armR,'UpperArm'+side,'accent' if style=='vest' else 'shirt',16);ell('Shoulder'+side,sh,(armR,armR,armR),'UpperArm'+side,'accent' if style=='vest' else 'shirt',1)
   rod('LowerSleeve'+side,el,wr+np.array([0,.025,0]),armR*.85,'ForearmPivot'+side,'accent' if style=='vest' else 'shirt',16);ell('Elbow'+side,el,(armR*.84,armR*.84,armR*.84),'ForearmPivot'+side,'accent' if style=='vest' else 'shirt',1)
   ell('Hand'+side,wr,(.066,.083,.052),'ForearmPivot'+side,'skin');ell('Thumb'+side,wr+np.array([-k*.047,.015,.028]),(.029,.046,.026),'ForearmPivot'+side,'skin',1)
   if style=='hoodie' and side=='L':box('Smartwatch',wr+np.array([0,.052,.055]),(.075,.045,.025),'ForearmPivot'+side,'black')
   legR=.090 if style=='vest' else .075 if style=='blouse' else .082
   rod('UpperTrouser'+side,hip,kn,legR,'ThighPivot'+side,'pants',16);ell('Knee'+side,kn,(legR*.96,legR*.96,legR*.96),'ShinPivot'+side,'pants',1);rod('LowerTrouser'+side,kn,ank,legR*.91,'ShinPivot'+side,'pants',16)
   shoe=(ank[0],.073,.076);ell('Shoe'+side,shoe,(.105,.073,.184),'FootPivot'+side,'shoe');box('Sole'+side,(shoe[0],.018,.076),(.20,.034,.33),'FootPivot'+side,'black')
  # Unique role badge on chest; intentionally no dangling handheld props during walking.
  box('Badge',(bw*.55,1.00,bd*.96),(.090,.11,.028),'Body','white');box('BadgeStripe',(bw*.55,1.033,bd*.96+.018),(.065,.023,.008),'Body','screen')
 return s,group_map,old_leaves

for file in ['office_runtime.glb','office_demo.glb','office_closed.glb']:
 j,b=readglb(SRC/file); original=copy.deepcopy(j['animations']); s,groups,leaves=make_agents(j)
 tmp=P/'_agents.glb';s.export(tmp);k,c=readglb(tmp);off=len(j['nodes']);j,b=merge(j,b,k,c)
 # Remove old render leaves, retaining all animated pivots and their exact transforms.
 for parent,ch in leaves:j['nodes'][parent]['children'].remove(ch)
 # Reparent new geometry groups from appended temporary world root to animated pivots.
 for idx,n in enumerate(j['nodes'][off:],off):
  if n.get('name') in groups:j['nodes'][groups[n['name']]]['children'].append(idx)
  if n.get('name')=='world':
   if idx in j['nodes'][0]['children']:j['nodes'][0]['children'].remove(idx)
   n['children']=[]
 assert j['animations']==original
 writeglb(P/file,j,b);print(file,len(leaves),'old parts replaced',len(original),'clips')
 if file=='office_runtime.glb':
  # A separate file for each character, with only its own clips. Keep stable indices.
  dest=P/'characters';dest.mkdir(exist_ok=True)
  for role in roles:
   a=copy.deepcopy(j);idx=next(i for i,n in enumerate(a['nodes']) if n.get('name')=='Agent_'+role);a['scenes']=[{'nodes':[idx]}];a['scene']=0;a['nodes'][idx]['translation']=[0,0,0];a['animations']=[x for x in a['animations'] if x['name'].startswith('Agent_'+role+'_')];writeglb(dest/(role+'.glb'),a,b)
  # lineup preview uses same exact meshes with root transforms repositioned only.
  a=copy.deepcopy(j);ids=[]
  for i,role in enumerate(roles):
   idx=next(i for i,n in enumerate(a['nodes']) if n.get('name')=='Agent_'+role);a['nodes'][idx]['translation']=[(i-2)*1.25,0,0];ids.append(idx)
  a['scenes']=[{'nodes':ids}];a['scene']=0;a.pop('animations',None);writeglb(P/'_lineup.glb',a,b)
tmp.unlink(missing_ok=True)
