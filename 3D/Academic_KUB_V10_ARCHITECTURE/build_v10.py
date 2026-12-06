import copy, json, struct, sys, zipfile
from pathlib import Path
import numpy as np
import trimesh as tm
from PIL import Image, ImageDraw, ImageFont
P=Path(__file__).resolve().parent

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

def mat(n,c,rough=.65,metal=0,alpha=255):
 return tm.visual.material.PBRMaterial(name=n,baseColorFactor=[*c,alpha],roughnessFactor=rough,metallicFactor=metal,alphaMode='BLEND' if alpha<255 else 'OPAQUE',doubleSided=alpha<255)
M={k:mat(k,c) for k,c in {'ivory':(231,225,209),'navy':(31,59,80),'oak':(189,151,106),'white':(249,247,240),'tile':(215,222,219),'dark':(44,53,59),'sage':(125,157,143),'blue':(34,104,154),'black':(24,31,36),'floor':(210,202,185),'roof':(197,198,188),'grout':(168,181,180),'warm':(255,231,181)}.items()}
M['metal']=mat('Brushed steel',(173,185,190),.3,.65); M['glass']=mat('Facade clear glass',(179,213,225),.22,0,40); M['frost']=mat('Privacy glass',(191,216,221),.6,0,170)
s=tm.Scene(); s.graph.update(frame_to='Architecture_V10',frame_from=s.graph.base_frame,matrix=np.eye(4))
def group(n):s.graph.update(frame_to=n,frame_from='Architecture_V10',matrix=np.eye(4));return n
F=group('Facade_V10'); W=group('Toilet'); K=group('Kitchenette'); D=group('Interior_details'); R=group('Roof_V10')
def add(n,m,c,material,g):
 m.visual=tm.visual.TextureVisuals(material=M[material] if isinstance(material,str) else material);s.add_geometry(m,geom_name=n,node_name=n,parent_node_name=g,transform=tm.transformations.translation_matrix(c))
def box(n,c,d,material,g):add(n,tm.creation.box(extents=d),c,material,g)
def ell(n,c,d,material,g,sub=2):m=tm.creation.icosphere(subdivisions=sub);m.apply_scale(d);add(n,m,c,material,g)
def rod(n,a,b,r,material,g):
 a,b=np.array(a),np.array(b);v=b-a;m=tm.creation.cylinder(radius=r,height=np.linalg.norm(v),sections=12);m.apply_transform(tm.geometry.align_vectors([0,0,1],v));add(n,m,(a+b)/2,material,g)
def upright(n,c,r,h,material,g):rod(n,(c[0],c[1]-h/2,c[2]),(c[0],c[1]+h/2,c[2]),r,material,g)
def sign(n,c,w,h,title,sub,g):
 img=Image.new('RGB',(768,200),(31,59,80)); d=ImageDraw.Draw(img);d.rectangle((0,0,12,199),fill=(86,181,204));f='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf';f2='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';sz=70
 while d.textlength(title,font=ImageFont.truetype(f,sz))>695:sz-=2
 d.text((30,25),title,font=ImageFont.truetype(f,sz),fill='white');d.text((31,128),sub,font=ImageFont.truetype(f2,31),fill=(175,211,225))
 # sign faces toward -Z (rearward), UV upright
 m=tm.Trimesh(vertices=[[-w/2,-h/2,0],[w/2,-h/2,0],[w/2,h/2,0],[-w/2,h/2,0]],faces=[[0,2,1],[0,3,2]],process=False);material=tm.visual.material.PBRMaterial(name=n,baseColorTexture=img,doubleSided=True,roughnessFactor=.8);m.visual=tm.visual.TextureVisuals(uv=[[1,0],[0,0],[0,1],[1,1]],material=material);s.add_geometry(m,geom_name=n,node_name=n,parent_node_name=g,transform=tm.transformations.translation_matrix(c))
# Original footprint: x +/-9.45, z -5.83..6.24. Exterior front, entrance at x=1.55.
def window_z(n,a,b,z,lo=.12,hi=3.05):
 box(n+'_Glass',((a+b)/2,(lo+hi)/2,z),(b-a-.045,hi-lo-.10,.028),'glass',F)
 for i,x in enumerate([a,b]):box(n+f'_Jamb{i}',(x,(lo+hi)/2,z),(.065,hi-lo,.075),'dark',F)
 for i,y in enumerate([lo,hi]):box(n+f'_Rail{i}',((a+b)/2,y,z),(b-a,.065,.075),'dark',F)
def window_x(n,a,b,x,lo=.12,hi=3.05):
 box(n+'_Glass',(x,(lo+hi)/2,(a+b)/2),(.028,hi-lo-.10,b-a-.045),'glass',F)
 for i,z in enumerate([a,b]):box(n+f'_Jamb{i}',(x,(lo+hi)/2,z),(.075,hi-lo,.065),'dark',F)
 for i,y in enumerate([lo,hi]):box(n+f'_Rail{i}',(x,y,(a+b)/2),(.075,.065,b-a),'dark',F)
for i,(a,b) in enumerate(zip([-9.42,-7.2,-5,-2.8,-.6,2.65,4.55],[ -7.2,-5,-2.8,-.6,.55,4.55,6.45])):window_z('Front_Window_%02d'%i,a,b,6.13)
# double door separate pivot parents, at entry with a lintel
for i,x in enumerate([.55,2.65]):box('Entrance_Jamb_'+str(i),(x,1.55,6.13),(.09,3,.09),'dark',F)
box('Entrance_Lintel',(1.6,2.42,6.13),(2.1,.09,.1),'dark',F);box('Entrance_Transom',(1.6,2.74,6.13),(1.98,.53,.03),'glass',F)
for tag,x,sg in [('L',.60,1),('R',2.60,-1)]:
 g='Entrance_Door_'+tag;s.graph.update(frame_to=g,frame_from=F,matrix=tm.transformations.translation_matrix((x,.13,6.13)))
 box(g+'_Glass',(sg*.49,1.12,0),(.94,2.19,.035),'glass',g)
 for q in [0,.98]:box(g+'_Stile_'+str(q),(sg*q,1.12,0),(.055,2.24,.07),'dark',g)
 for q in [.02,2.22]:box(g+'_Rail_'+str(q),(sg*.49,q,0),(1.02,.06,.07),'dark',g)
 rod(g+'_Pull',(sg*.84,.87,.065),(sg*.84,1.23,.065),.022,'metal',g)
for side,x,end in [('L',-9.42,6.13),('R',9.42,2.68)]:
 edges=np.linspace(-3.05,end,5)
 for i,(a,b) in enumerate(zip(edges[:-1],edges[1:])):window_x(f'Side_{side}_Window_{i}',a,b,x)
# Bathroom 2.95 x 3.43 m, inside plinth. entrance from shared corridor (negative z).
box('Toilet_Tile_Floor',(7.95,.105,4.42),(2.94,.035,3.44),'tile',W)
for i,x in enumerate(np.linspace(6.55,9.35,7)):box('Toilet_Grout_X_'+str(i),(x,.125,4.42),(.013,.004,3.40),'grout',W)
for i,z in enumerate(np.linspace(2.77,6.07,7)):box('Toilet_Grout_Z_'+str(i),(7.95,.125,z),(2.92,.004,.013),'grout',W)
for n,c,d in [('Left',(6.48,1.35,4.42),(.13,2.48,3.55)),('Right',(9.43,1.35,4.42),(.13,2.48,3.55)),('Front',(7.95,1.35,6.12),(2.96,2.48,.13)),('Entry_Left',(6.76,1.35,2.72),(.62,2.48,.13)),('Entry_Right',(8.80,1.35,2.72),(1.25,2.48,.13)),('Entry_Head',(7.55,2.46,2.72),(1.02,.26,.13))]:box('Toilet_Wall_'+n,c,d,'ivory',W)
# Door open inward, not transparent; pivot at left jamb.
s.graph.update(frame_to='Toilet_Door',frame_from=W,matrix=tm.transformations.translation_matrix((7.08,.13,2.78)))
box('Toilet_Door_Leaf',(0,1.04,.49),(.065,2.06,.98),'navy','Toilet_Door');rod('Toilet_Door_Handle',(-.065,1.03,.82),(-.065,1.03,.94),.025,'metal','Toilet_Door')
sign('Toilet_Sign',(7.55,2.44,2.64),.95,.23,'ТУАЛЕТ','WC',W)
# privacy stalls across rear of WC, 1.35 m deep; one stall door open
box('Toilet_Stall_Divider',(7.95,1.15,5.35),(.085,2.02,1.39),'sage',W)
for i,x in enumerate([7.22,8.69]):
 box('Toilet_Stall_Front_'+str(i),(x+.49,1.15,4.72),(.47,2.02,.08),'sage',W)
 box('Toilet_Stall_Door_'+str(i),(x-.19,1.15,5.03),(.065,1.95,.68),'sage',W)
 upright('Toilet_Pedestal_'+str(i),(x,.31,5.55),.17,.36,'white',W);ell('Toilet_Bowl_'+str(i),(x,.53,5.48),(.27,.16,.35),'white',W)
 # seat ring and inset dark bowl
 ell('Toilet_Bowl_Inner_'+str(i),(x,.655,5.43),(.17,.018,.22),'tile',W);box('Toilet_Cistern_'+str(i),(x,.77,5.88),(.47,.45,.22),'white',W)
# vanity along right wall, sink and mirror face the room
box('Toilet_Vanity',(9.07,.55,3.7),(.58,.84,1.16),'oak',W);box('Toilet_Vanity_Top',(9.04,1.0,3.7),(.67,.11,1.25),'white',W)
ell('Toilet_Sink',(9.01,1.075,3.7),(.23,.045,.33),'tile',W);rod('Toilet_Faucet',(9.25,1.06,3.7),(9.25,1.24,3.7),.025,'metal',W);rod('Toilet_Spout',(9.25,1.24,3.7),(9.07,1.24,3.7),.025,'metal',W)
box('Toilet_Mirror',(9.345,1.66,3.7),(.025,.72,.95),'metal',W);box('Toilet_Soap',(9.05,1.16,4.13),(.10,.16,.10),'navy',W)
box('Toilet_Frosted_Window',(9.35,1.96,5.43),(.03,.56,1.12),'frost',W) # privacy window inset decorative interior, solid exterior wall remains
# invisible logical waypoint, not sphere geometry
s.graph.update(frame_to='WP_Toilet',frame_from=W,matrix=tm.transformations.translation_matrix((7.58,.13,3.77)))
s.graph.update(frame_to='WP_ToiletDoor',frame_from=W,matrix=tm.transformations.translation_matrix((7.58,.09,2.12)))
# Kitchen run along right boundary, avoiding the V9 corridor along z=-1.7.
for i,z in enumerate([-.24,.43,1.10]):
 box('Kitchen_Cabinet_'+str(i),(9.03,.53,z),(.65,.86,.64),'oak',K);box('Kitchen_Door_'+str(i),(8.69,.55,z),(.045,.73,.58),'ivory',K);rod('Kitchen_Pull_'+str(i),(8.65,.79,z-.14),(8.65,.79,z+.14),.018,'metal',K)
box('Kitchen_Counter',(8.98,1.00,.43),(.78,.12,2.0),'white',K);box('Kitchen_Backsplash',(9.38,1.35,.43),(.06,.62,2.0),'sage',K)
box('Kitchen_Microwave',(8.99,1.24,-.23),(.50,.34,.57),'dark',K);box('Kitchen_Microwave_Door',(8.725,1.24,-.23),(.03,.25,.39),'black',K);box('Kitchen_Microwave_Display',(8.71,1.27,-.46),(.025,.08,.07),'blue',K)
box('Kitchen_CoffeeMachine',(9.04,1.30,.44),(.48,.49,.40),'navy',K);box('Kitchen_CoffeeMachine_Panel',(8.785,1.39,.44),(.025,.12,.25),'black',K);upright('Kitchen_Cup',(8.78,1.10,.44),.056,.10,'white',K)
ell('Kitchen_Sink',(8.99,1.06,1.10),(.27,.035,.23),'metal',K);rod('Kitchen_Tap',(9.22,1.06,1.10),(9.22,1.29,1.10),.022,'metal',K);rod('Kitchen_Tap_End',(9.22,1.29,1.10),(9.02,1.29,1.10),.022,'metal',K)
box('Kitchen_Fridge',(9.02,.87,1.98),(.72,1.52,.65),'white',K);box('Kitchen_Fridge_Door',(8.64,.87,1.98),(.055,1.46,.61),'metal',K);rod('Kitchen_Fridge_Handle',(8.60,.85,2.18),(8.60,1.28,2.18),.022,'dark',K)
s.graph.update(frame_to='WP_Kitchen',frame_from=K,matrix=tm.transformations.translation_matrix((7.95,.09,.45)))
# Wall accents on WC exterior visible from lounge.
for z in np.linspace(3.0,5.95,12):box('WC_Exterior_Slat_'+str(round(z,2)),(6.40,1.32,z),(.045,2.37,.075),'oak',D)
# Roof fascia closes the gap above windows and the solid rear walls in exterior mode.
box('Roof_Front_Fascia',(-1.48,3.31,6.13),(15.88,.53,.16),'ivory',R)
box('Roof_WC_Front_Upper',(7.95,3.08,6.12),(2.96,.97,.16),'ivory',R)
box('Roof_WC_Right_Upper',(9.43,3.08,4.42),(.16,.97,3.55),'ivory',R)
box('Roof_Rear_Fascia',(0,3.49,-5.82),(18.9,.18,.18),'ivory',R)
for tag,x in [('L',-9.42),('R',9.42)]:
 box('Roof_Side_Back_Fascia_'+tag,(x,3.24,-4.43),(.16,.67,2.76),'ivory',R)
 end=6.13 if tag=='L' else 2.68
 box('Roof_Side_Fascia_'+tag,(x,3.31,(-3.05+end)/2),(.16,.53,end+3.05),'ivory',R)
# Flat roof, hidden by default in cutaway. Independent geometry.
box('Roof_Main', (0,3.69,.16),(19.18,.23,12.32),'roof',R)
for x in [-9.53,9.53]:box('Roof_Parapet_X_'+str(x),(x,3.92,.16),(.12,.24,12.32),'navy',R)
for z in [-5.94,6.26]:box('Roof_Parapet_Z_'+str(z),(0,3.92,z),(19.18,.24,.12),'navy',R)
for x in [-6.9,-2.35,2.35,6.9]:
 box('Roof_Ceiling_Light_Rear_'+str(x),(x,3.47,-3.8),(1.65,.07,.28),'warm',R);box('Roof_Ceiling_Light_Front_'+str(x),(x,3.47,3.7),(1.65,.07,.28),'warm',R)
# Keep source animation channels untouched, delete old annex/facade from reachable root; shift lounge furniture.
# Save temporary geometry as two independent glb layers.
def layer(path,roof=False):
 g=copy.deepcopy(s); root=g.graph.transforms.parents.get('Roof_V10');
 for n in list(g.graph.nodes_geometry):
  p=n; ancestors=[]
  while p in g.graph.transforms.parents:
   p=g.graph.transforms.parents[p];ancestors.append(p)
  isroof='Roof_V10' in ancestors
  if isroof!=roof:g.delete_geometry(g.graph[n][1])
 # remove unused group nodes by export JSON filtering later; separate scene root names.
 g.export(path)
# export all once and split by disconnection at group level (keeps exact transforms and binary)
raw=P/'architecture_layer.glb';s.export(raw); aj,ab=readglb(raw)
root=next(i for i,n in enumerate(aj['nodes']) if n.get('name')=='Architecture_V10'); roof_idx=next(i for i,n in enumerate(aj['nodes']) if n.get('name')=='Roof_V10')
cut=copy.deepcopy(aj);cut['nodes'][root]['children'].remove(roof_idx)
roofj=copy.deepcopy(aj);roofj['nodes'][root]['children']=[roof_idx]
writeglb(P/'roof.glb',roofj,ab)
# source GLBs supplied by V9 archive
source=Path(sys.argv[1]) if len(sys.argv)>1 else P.parent/'Academic_KUB_V9_LIVE_OFFICE.zip'
with zipfile.ZipFile(source) as z:
 for oldname,newname in [('office_demo.glb','office_demo.glb'),('office_runtime.glb','office_runtime.glb')]:
  temp=P/('_'+oldname);temp.write_bytes(z.read(oldname));j,b=readglb(temp);temp.unlink(); original=copy.deepcopy(j['animations'])
  skip=lambda n:n.startswith(('ToiletAnnex_','FrontFacade_','SideFacade_','CoffeeStation_Base','CoffeeStation_Top','CoffeeCup_')) or n in ('WP_Toilet','CoffeeMachine')
  for i in list(j['nodes'][0]['children']):
   n=j['nodes'][i]; name=n.get('name','')
   if skip(name):j['nodes'][0]['children'].remove(i);n.clear();n['name']='Retired_'+str(i);continue
   if name.startswith(('Sofa_','Armchair_','CoffeeTable','CoffeeLeg_','Lounge_Rug')):
    if 'matrix' in n:n['matrix'][12]-=1.6
    else:n.setdefault('translation',[0,0,0])[0]-=1.6
    if name=='Lounge_Rug':
     # slightly narrow rug at right to clear WC wall
     if 'matrix' in n:n['matrix'][0]*=.88
   # Existing base coffee station left stays (the old duplicate in rear removed).
  j,b=merge(j,b,cut,ab);assert j['animations']==original
  writeglb(P/newname,j,b)
  if oldname=='office_demo.glb':
   # same nodes; attach the already merged roof node, no change to animations
   idx=next(i for i,n in enumerate(j['nodes']) if n.get('name')=='Architecture_V10');ri=next(i for i,n in enumerate(j['nodes']) if n.get('name')=='Roof_V10');j['nodes'][idx]['children'].append(ri);writeglb(P/'office_closed.glb',j,b)
 routes=json.loads(z.read('routes.json'));routes['additional_waypoints']={'WP_Toilet':[7.58,.13,3.77],'WP_ToiletDoor':[7.58,.09,2.12],'WP_Kitchen':[7.95,.09,.45]};(P/'routes.json').write_text(json.dumps(routes,indent=2,ensure_ascii=False))
raw.unlink()
print('Generated demo, runtime, closed, roof')
