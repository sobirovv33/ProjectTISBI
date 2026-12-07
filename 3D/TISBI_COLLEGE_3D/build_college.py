from pathlib import Path
import math, json, re
import numpy as np
import trimesh
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import unary_union, triangulate
from PIL import Image, ImageDraw, ImageFont
P=Path(__file__).resolve().parent
S=trimesh.Scene(); rng=np.random.default_rng(42)
# Plan coordinates in metres, inferred from supplied sketch (not survey dimensions).
outline=[(0,0),(4.8,-3.2),(23.5,-3.2),(23.5,10.5),(24.6,14.5),(25.1,17.5),(24.7,21),(23.6,24.4),(22.4,27.2),(24.7,27.2),(24.7,33.4),(20.6,33.4),(20.6,30.4),(16.8,30.4),(13.3,31.5),(10.8,32),(8.8,31.8),(6.2,31.2),(3.8,30.2),(3.8,24.8),(0,24.8)]
def rect(a,b,c,d):return [(a,b),(c,b),(c,d),(a,d)]
rooms={
 '107':[(0,0),(4.8,-3.2),(4.8,8.0),(0,8.0)],
 '106':rect(4.8,-3.2,16.2,.4),'105':rect(16.2,-3.2,23.5,.4),
 'WT':rect(0,8,4.8,11.4),'MT':rect(0,11.4,4.8,14.8),'MED':rect(0,14.8,4.8,24.8),
 '108':rect(7.2,4.4,16.2,8.2),'109':rect(7.2,8.2,16.2,11.8),
 '110':rect(7.2,14.1,16.2,17.2),'111':rect(7.2,17.2,16.2,21.3),
 '104':rect(19.5,4.4,23.5,7.3),'103':rect(19.5,7.3,23.5,10.5),
 '102':[(19.5,10.5),(23.5,10.5),(24.6,14.5),(25.1,17.5),(19.5,17.5)],
 '101':[(19.5,17.5),(25.1,17.5),(24.7,21),(23.6,24.4),(22.4,27.2),(19.5,27.2)],
 '114':[(3.8,24.8),(8.8,24.8),(8.8,31.8),(6.2,31.2),(3.8,30.2)],
 '113':[(8.8,24.8),(10.8,24.8),(10.8,32),(8.8,31.8)],
 '112':[(10.8,24.8),(13.3,24.8),(13.3,31.5),(10.8,32)],
 'EXTRA':[(13.3,24.8),(16.8,24.8),(16.8,30.4),(13.3,31.5)]}
# Door midpoint on a room boundary, width and inward vector.
doors={ '107':(4.8,4.2,1.05,(-1,0)), '106':(11,.4,1.12,(0,-1)), '105':(20.5,.4,1.05,(0,-1)),
 'WT':(4.8,9.6,.95,(-1,0)), 'MT':(4.8,13.1,.95,(-1,0)), 'MED':(4.8,22.2,1.1,(-1,0)),
 '108':(16.2,6.4,1.12,(-1,0)), '109':(16.2,10.1,1.12,(-1,0)), '110':(14.1,14.1,1.1,(0,1)), '111':(12.7,21.3,1.12,(0,-1)),
 '104':(19.5,5.8,1.0,(1,0)), '103':(19.5,9.0,1.0,(1,0)), '102':(19.5,13.4,1.1,(1,0)), '101':(19.5,25.1,1.1,(1,0)),
 '114':(6.2,24.8,1.05,(0,1)), '113':(9.8,24.8,.9,(0,1)), '112':(12.05,24.8,.95,(0,1)), 'EXTRA':(15.05,24.8,1.0,(0,1)), 'ENTRANCE':(22.65,33.4,2.0,(0,-1))}
POLY=Polygon(outline); RP={n:Polygon(v) for n,v in rooms.items()}
M={}
def mat(n,c,rough=.65,metal=0,alpha=255):
 kw={'alphaMode':'BLEND','doubleSided':True} if alpha!=255 else {}
 M[n]=trimesh.visual.material.PBRMaterial(name=n,baseColorFactor=[*c,alpha],roughnessFactor=rough,metallicFactor=metal,**kw);return M[n]
for n,c in {'foundation':(55,72,86),'tile':(220,225,226),'floor':(211,199,179),'wall':(242,241,233),'wall_outer':(178,202,218),'cap':(76,94,109),'navy':(22,66,103),'blue':(31,116,167),'chair':(63,121,161),'fabric':(84,142,175),'oak':(200,161,110),'wood':(148,107,70),'ink':(40,50,62),'white':(245,247,247),'screen':(45,91,123),'paper':(248,242,216),'plant':(73,130,82),'plant2':(99,154,89),'pot':(220,222,215),'steel':(163,174,184),'tile_wc':(199,218,224),'water':(102,163,193),'red':(198,73,66),'yellow':(229,178,76),'green':(103,159,117),'purple':(135,111,167),'orange':(220,139,74),'darktile':(111,139,153),'beige':(225,218,205)}.items():mat(n,c)
mat('glass',(165,210,230),.16,.05,62)
mat('frosted',(195,221,230),.45,0,165)
mat('mirror',(180,205,219),.12,.75)
mat('steel_polished',(180,191,199),.3,.6)

def add(n,m,material,T=None):
 m.visual=trimesh.visual.TextureVisuals(material=M[material] if isinstance(material,str) else material) if not isinstance(m.visual,trimesh.visual.TextureVisuals) else m.visual
 S.add_geometry(m,geom_name=n,node_name=n,transform=np.eye(4) if T is None else T)
def tf(x,y,z,angle=0):
 t=trimesh.transformations.rotation_matrix(angle,[0,0,1]);t[:3,3]=[x,y,z];return t
def box(n,x,y,z,dx,dy,dz,m,angle=0):
 if min(dx,dy,dz)<=1e-6:return
 add(n,trimesh.creation.box(extents=[dx,dy,dz]),m,tf(x,y,z,angle))
def ball(n,x,y,z,sizes,m,sub=1):
 g=trimesh.creation.icosphere(subdivisions=sub);g.apply_scale(sizes);add(n,g,m,tf(x,y,z))
def cyl(n,x,y,z,r,h,m,sections=16):add(n,trimesh.creation.cylinder(radius=r,height=h,sections=sections),m,tf(x,y,z))
def rod(n,a,b,r,m):
 a=np.array(a);b=np.array(b);d=b-a;g=trimesh.creation.cylinder(radius=r,height=np.linalg.norm(d),sections=10);t=trimesh.geometry.align_vectors([0,0,1],d);t[:3,3]=(a+b)/2;add(n,g,m,t)
def prism(n,p,z0,z1,m):
 vs=[];fs=[]
 for tri in triangulate(p):
  if not p.covers(tri):continue
  coords=list(tri.exterior.coords)[:3];idx=len(vs);vs.extend([(x,y,z1) for x,y in coords]+[(x,y,z0) for x,y in coords]);fs.extend([[idx,idx+1,idx+2],[idx+5,idx+4,idx+3]])
 for ring in [p.exterior,*p.interiors]:
  for a,b in zip(list(ring.coords),list(ring.coords)[1:]):
   i=len(vs);vs.extend([(*a,z0),(*b,z0),(*b,z1),(*a,z1)]);fs.extend([[i,i+1,i+2],[i,i+2,i+3]])
 g=trimesh.Trimesh(vertices=vs,faces=fs,process=True);g.fix_normals();add(n,g,m)
def beam(n,a,b,z0,z1,w,m):
 a=np.array(a);b=np.array(b);d=b-a;mid=(a+b)/2;box(n,*mid,(z0+z1)/2,np.linalg.norm(d),w,z1-z0,m,math.atan2(d[1],d[0]))
# A continuous slab and separate room finishes, corridors remain continuous.
prism('ARCH_Base',POLY,-.33,-.08,'foundation');prism('ARCH_Corridor_Floor',POLY,-.08,0,'tile')
for n,p in RP.items():prism('ROOM_'+n+'_Floor',p.buffer(-.08,join_style=2),0,.018,'tile_wc' if n in ('WT','MT','MED') else 'floor')
# Thin tile joints only in circulation space, not through rooms.
free=POLY.difference(unary_union(list(RP.values())))
for axis in [0,1]:
 lo,hi=(-4,35) if axis else (0,26)
 for t in np.arange(lo,hi,.8):
  line=LineString([(t,-5),(t,35)] if axis==0 else [(-1,t),(27,t)])
  result=free.intersection(line)
  for k,g in enumerate(getattr(result,'geoms',[result])):
   if g.geom_type=='LineString' and g.length>.2:beam(f'ARCH_Grout_{axis}_{t:.1f}_{k}',g.coords[0],g.coords[-1],.001,.004,.012,'darktile')
# Walls noded at all intersections; classify external vs internal.
all_lines=unary_union([POLY.boundary,*[p.boundary for p in RP.values()]])
segments=[]
for l in getattr(all_lines,'geoms',[all_lines]):
 for a,b in zip(list(l.coords),list(l.coords)[1:]):
  if np.linalg.norm(np.array(b)-a)>.05:segments.append((np.array(a),np.array(b)))
H=2.45;TH=.15;used=set()
for i,(a,b) in enumerate(segments):
 L=np.linalg.norm(b-a);u=(b-a)/L; normal=np.array([-u[1],u[0]]);mid=(a+b)/2;ext=POLY.boundary.distance(Point(mid))<1e-5
 cut=[]
 for n,(x,y,w,inward) in doors.items():
  p=np.array([x,y]);d=(p-a)@u
  if abs((p-a)@normal)<1e-5 and w/2+.02<d<L-w/2-.02:
   cut.append((d-w/2,d+w/2,'door',n,inward));used.add(n)
 if ext and not cut and L>1.8:
  # glazing on exterior classroom wall, not through the floor or room partitions
  room_here=[n for n,p in RP.items() if p.boundary.distance(Point(mid))<1e-5]
  if room_here:
   count=max(1,int(L/2.7));span=L/count
   for j in range(count):
    d=(j+.5)*span;w=min(1.65,span-.48)
    if w>.65:cut.append((d-w/2,d+w/2,'window',room_here[0],None))
 cut.sort();base='wall_outer' if ext else 'wall';prev=0;prefix=f'ARCH_Wall_{i:03d}'
 def section(l,r,z0,z1,material=base,width=TH,suffix=''):
  if r-l>.008:beam(prefix+'_'+suffix,a+u*l,a+u*r,z0,z1,width,material)
 for j,(l,r,kind,n,inward) in enumerate(cut):
  section(prev,l,0,H,suffix=f'body{j}');section(prev,l,H,H+.055,'cap',TH+.02,f'cap{j}');w=r-l;p=a+u*((l+r)/2)
  if kind=='window':
   section(l,r,0,.82,suffix=f'sill{j}');section(l,r,2.15,H,suffix=f'header{j}');section(l,r,H,H+.055,'cap',TH+.02,f'wcap{j}')
   section(l,r,.82,.89,'white',TH+.04,f'windowSill{j}');section(l,r,2.09,2.15,'white',TH+.02,f'windowHead{j}')
   section(l,r,.89,2.09,'frosted' if n in ('WT','MT') else 'glass',.028,f'Glass_{j}')
   for k,t in enumerate([l+.025,(l+r)/2,r-.025]):section(t-.023,t+.023,.89,2.09,'white',TH+.015,f'mullion{j}_{k}')
  else:
   # open door leaf inside the room. The doorway remains a genuine gap.
   section(l,l+.055,0,2.18,'oak',TH+.035,f'DoorJambA_{n}');section(r-.055,r,0,2.18,'oak',TH+.035,f'DoorJambB_{n}');section(l,r,2.12,2.18,'oak',TH+.035,f'DoorHead_{n}')
   if n!='ENTRANCE':
    hinge=a+u*(l+.06);end=hinge+np.array(inward)*(w-.12);beam('DOOR_'+n,hinge,end,.025,2.1,.055,'oak')
    pp=end-np.array(inward)*.12;ball('DOOR_'+n+'_Handle',*pp,1.03,(.047,.047,.047),'steel_polished')
  prev=r
 section(prev,L,0,H,suffix='last');section(prev,L,H,H+.055,'cap',TH+.02,'lastcap')
assert used==set(doors),(set(doors)-used)
# Textured labels and original logo image, not baked into a single image of the model.
font=Path('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf')
def plaque(text,sub=None,background=(21,65,103),size=(512,160)):
 img=Image.new('RGB',size,background);d=ImageDraw.Draw(img);f=ImageFont.truetype(str(font),int(size[1]*(.49 if sub else .63)))
 while d.textbbox((0,0),text,font=f)[2]>size[0]-30:f=ImageFont.truetype(str(font),f.size-2)
 d.text((size[0]/2,size[1]*(.39 if sub else .49)),text,font=f,fill='white',anchor='mm')
 if sub:d.text((size[0]/2,size[1]*.78),sub,font=ImageFont.truetype(str(font),int(size[1]*.17)),fill=(173,220,241),anchor='mm')
 return img
def panel(n,c,w,h,img,angle=0,horizontal=False):
 if horizontal:v=np.array([[-w/2,h/2,0],[w/2,h/2,0],[w/2,-h/2,0],[-w/2,-h/2,0]])
 else:v=np.array([[-w/2,0,-h/2],[w/2,0,-h/2],[w/2,0,h/2],[-w/2,0,h/2]])
 g=trimesh.Trimesh(vertices=v,faces=[[0,1,2],[0,2,3]],process=False);m=trimesh.visual.material.PBRMaterial(name=n+'_Texture',baseColorTexture=img,roughnessFactor=.8,doubleSided=True);g.visual=trimesh.visual.TextureVisuals(uv=[[0,0],[1,0],[1,1],[0,1]],material=m);add(n,g,m,tf(*c,angle))
# Furniture. Each desk+chair footprint is tested inside the room, away from doorway and door swing.
occupied={n:[] for n in rooms};stations={};door_clear={}
for n,p in RP.items():
 x,y,w,iv=doors[n];iv=np.array(iv);a=Point(x,y);door_clear[n]=LineString([(x,y),tuple(np.array([x,y])+iv*1.55)]).buffer(.75,cap_style=2)
def chair(n,x,y,angle=0):
 def B(s,dx,dy,z,w,d,h,m):
  c= np.array([x,y])+np.array([[math.cos(angle),-math.sin(angle)],[math.sin(angle),math.cos(angle)]])@np.array([dx,dy]);box(n+s,*c,z,w,d,h,m,angle)
 cyl(n+'_Stem',x,y,.28,.046,.42,'ink');B('_Seat',0,0,.51,.47,.46,.11,'chair');B('_Back',0,.2,.83,.47,.105,.51,'chair')
 for j in range(5):
  t=j*2*math.pi/5;xx=x+.28*math.cos(t);yy=y+.28*math.sin(t);rod(n+f'_Base{j}',(x,y,.15),(xx,yy,.10),.022,'ink');ball(n+f'_Wheel{j}',xx,yy,.055,(.045,.045,.05),'ink',0)
def desk(n,x,y,angle=0):
 co,si=math.cos(angle),math.sin(angle)
 def pt(dx,dy):return(x+co*dx-si*dy,y+si*dx+co*dy)
 def B(s,dx,dy,z,w,d,h,m):box(n+s,*pt(dx,dy),z,w,d,h,m,angle)
 B('_Top',0,0,.78,1.22,.60,.075,'oak')
 for i,dx in enumerate([-.53,.53]):
  for j,dy in enumerate([-.23,.23]):B(f'_Leg{i}{j}',dx,dy,.375,.055,.055,.72,'ink')
 B('_MonitorFoot',0,-.14,.84,.25,.17,.035,'ink');B('_MonitorStand',0,-.15,.98,.045,.055,.24,'ink');B('_Monitor',0,-.17,1.17,.48,.075,.31,'ink');B('_Display',0,-.121,1.17,.43,.017,.25,'screen');B('_Keyboard',0,.105,.83,.37,.12,.021,'ink');B('_Mouse',.3,.11,.84,.065,.10,.026,'white');B('_Notebook',-.42,.07,.84,.16,.22,.025,'paper');chair(n+'_Chair',*pt(0,.72),angle)

def reserve(n,poly):
 if not RP[n].buffer(-.20).covers(poly) or poly.intersects(door_clear[n]) or any(poly.intersects(o) for o in occupied[n]):return False
 occupied[n].append(poly);return True

def plant(n,x,y):
 cyl(n+'_Pot',x,y,.19,.17,.34,'pot');cyl(n+'_Soil',x,y,.365,.145,.025,'wood')
 for j in range(6):
  a=j*math.tau/6;xx=x+.13*math.cos(a);yy=y+.13*math.sin(a);ball(n+f'_Leaf{j}',xx,yy,.63+(j%3)*.12,(.105,.13,.25),'plant' if j%2 else 'plant2',1)
def shelf(n,x,y,a=0):
 def B(s,dx,dy,z,w,d,h,m):
  co,si=math.cos(a),math.sin(a);box(n+s,x+co*dx-si*dy,y+si*dx+co*dy,z,w,d,h,m,a)
 B('_Back',0,-.17,.83,.83,.055,1.62,'wood')
 for side in [-1,1]:B('_Side'+str(side),side*.39,0,.83,.055,.36,1.62,'oak')
 for j,z in enumerate([.04,.44,.84,1.24,1.62]):B(f'_Shelf{j}',0,0,z,.83,.37,.055,'oak')
 for j in range(4):
  for k in range(5):B(f'_Book{j}_{k}',-.29+k*.135,.025,.20+j*.4,.085,.19,.26,['blue','paper','red','green','purple'][k])

def label(n):
 p=RP[n];x,y,w,iv=doors[n];iv=np.array(iv);out=-iv;tan=np.array([-iv[1],iv[0]]);c=np.array([x,y])+tan*(w/2+.28)+out*.085
 # plaque adjacent to door, on corridor-facing wall. also a floor identifier at the door's inside.
 txt={'WT':'ЖТ','MT':'МТ','MED':'МЕДПУНКТ','EXTRA':'РЕЗЕРВ'}.get(n,n)
 # wall plane front is -Y in local coordinates; orient to corridor
 ang=math.atan2(out[0],-out[1]);panel('SIGN_'+n+'_Door',(*c,1.66),.53 if n!='MED' else .75,.26,plaque(txt),ang)
 # floor marker within room near doorway; avoids furniture reservation
 cc=np.array([x,y])+iv*.65
 # horizontal orientation aligned with plan, readable from south
 panel('SIGN_'+n+'_Floor',(*cc,.029),.92 if n not in ('MED','EXTRA') else 1.40,.44,plaque(txt),0,True)
 # Small horizontal room sign mounted on the wall cap next to the doorway.
 cc2=np.array([x,y])+tan*(w/2+.36)
 box('SIGN_'+n+'_TopPlate',*cc2,2.53,.95 if n not in ('MED','EXTRA') else 1.38,.37,.05,'navy')
 panel('SIGN_'+n+'_Top',(*cc2,2.56),.92 if n not in ('MED','EXTRA') else 1.35,.35,plaque(txt),0,True)
for n in rooms:label(n)
# All numbered rooms + unnumbered reserve have workstations. Narrow rooms are furnished lengthwise.
for n,p in RP.items():
 if n in ('WT','MT','MED'):continue
 xmin,ymin,xmax,ymax=p.bounds;stations[n]=[]
 # candidates with rotation; select distributed grid, reserve desk and chair area.
 angle=math.pi/2 if xmax-xmin<3.0 else 0
 dx,dy=(1.58,1.34) if angle else (1.34,1.58)
 candidates=[]
 for y in np.arange(ymin+.68,ymax-.30,dy+.20):
  for x in np.arange(xmin+.68,xmax-.30,dx+.18):
   center=np.array([x,y])+np.array([-math.sin(angle),math.cos(angle)])*.34
   f=Polygon(rect(center[0]-dx/2,center[1]-dy/2,center[0]+dx/2,center[1]+dy/2))
   candidates.append((x,y,f))
 # small rooms at least one, large rooms max 6, keep ample walking space
 target=min(6,max(1,int(p.area/5.8)))
 for x,y,f in candidates:
  if len(stations[n])>=target:break
  if reserve(n,f):
   j=len(stations[n]);desk(f'ROOM_{n}_Desk{j+1}',x,y,angle);stations[n].append([round(x,2),round(y,2)])
 if not stations[n]:
  # alternate grid, preserve clear access
  for a in [0,math.pi/2,math.pi,-math.pi/2]:
   if stations[n]:break
   for x in np.arange(xmin+.55,xmax-.4,.25):
    if stations[n]:break
    for y in np.arange(ymin+.55,ymax-.4,.25):
     cx=x-math.sin(a)*.34;cy=y+math.cos(a)*.34;wx,wy=(1.34,1.58) if abs(math.sin(a))<.5 else (1.58,1.34)
     if reserve(n,Polygon(rect(cx-wx/2,cy-wy/2,cx+wx/2,cy+wy/2))):desk(f'ROOM_{n}_Desk1',x,y,a);stations[n].append([round(x,2),round(y,2)]);break
 assert stations[n],n
 # accessories from leftover free space (near edges)
 for x,y in [(xmin+.70,ymax-.58),(xmax-.70,ymax-.58),(xmin+.70,ymin+.58),(xmax-.70,ymin+.58),(xmin+1.5,ymax-.58),(xmax-1.5,ymax-.58)]:
  if reserve(n,Polygon(rect(x-.46,y-.25,x+.46,y+.25))):shelf('ROOM_'+n+'_Shelf',x,y,math.pi if y>p.centroid.y else 0);break
 for x,y in [(xmax-.55,ymax-.55),(xmin+.55,ymax-.55),(xmax-.55,ymin+.55),(xmin+.55,ymin+.55)]:
  if reserve(n,Point(x,y).buffer(.28)):plant('ROOM_'+n+'_Plant',x,y);break
 # Wall board mounted on a non-exterior boundary. No footprint in the room.
 for aa,bb in zip(list(p.exterior.coords),list(p.exterior.coords)[1:]):
  aa,bb=np.array(aa),np.array(bb);ll=np.linalg.norm(bb-aa);cc=(aa+bb)/2
  if ll<2.0 or POLY.boundary.distance(Point(cc))<.01:continue
  if Point(cc).distance(Point(*doors[n][:2]))<1.2:continue
  unit=(bb-aa)/ll;normal=np.array([-unit[1],unit[0]])
  if not p.contains(Point(cc+normal*.18)):normal=-normal
  ang=math.atan2(normal[0],-normal[1]);cc=cc+normal*.102
  board=Image.new('RGB',(512,256),(246,244,229));d=ImageDraw.Draw(board)
  d.rectangle((0,0,511,255),outline=(82,112,129),width=12);d.rectangle((24,20,488,59),fill=(36,86,123));d.text((256,40),'ПЛАН РАБОТЫ',font=ImageFont.truetype(str(font),24),fill='white',anchor='mm')
  for k in range(3):
   d.rectangle((36+k*155,84,151+k*155,210),fill=[(232,210,149),(186,215,207),(181,211,232)][k]);d.line((50+k*155,121,137+k*155,121),fill=(103,117,120),width=3);d.line((50+k*155,145,127+k*155,145),fill=(103,117,120),width=3)
  panel('ROOM_'+n+'_Board',(*cc,1.65),1.55,.78,board,ang);break
# Medical room: desk, examination bed, cabinet, partition, first aid.
desk('MED_Desk',1.1,20.35);stations['MED']=[[1.1,20.35]]
box('MED_Bed_Frame',1.05,16.8,.58,.78,1.95,.17,'ink');box('MED_Bed_Mattress',1.05,16.8,.76,.81,1.97,.22,'fabric');box('MED_Pillow',1.05,16.1,.91,.63,.38,.12,'white')
for x in [.75,1.35]:
 for y in [16,17.6]:box(f'MED_BedLeg_{x}_{y}',x,y,.28,.07,.07,.56,'steel')
box('MED_Cabinet',3.85,15.3,.95,.92,.45,1.87,'white');box('MED_FirstAid',.3,18.5,1.55,.35,.55,.56,'white');box('MED_Cross1',.51,18.5,1.55,.04,.28,.085,'red');box('MED_Cross2',.51,18.5,1.55,.04,.085,.28,'red')
box('MED_PrivacyScreen',2.35,16.9,1.0,.055,1.8,1.75,'frosted')
# Two separate restrooms. Actual bowl opening, seat rim, tank, sink, mirrors and opaque stalls.
for n,y0 in [('WT',8),('MT',11.4)]:
 for j,y in enumerate([y0+.68,y0+2.05]):
  pre=f'{n}_WC{j+1}'
  box(pre+'_Tank',.4,y,.73,.35,.39,.46,'white');ball(pre+'_Pedestal',.80,y,.27,(.24,.19,.27),'white')
  # bowl as an elliptical ring with inner open profile
  verts=[];faces=[];N=24
  for z,rx,ry in [(.34,.25,.19),(.46,.33,.23),(.51,.34,.235),(.51,.25,.16),(.39,.19,.12)]:
   for i in range(N):a=i*math.tau/N;verts.append((.85+rx*math.cos(a),y+ry*math.sin(a),z))
  for k in range(4):
   for i in range(N):a=k*N+i;b=k*N+(i+1)%N;faces.extend([[a,b,b+N],[a,b+N,a+N]])
  add(pre+'_Bowl',trimesh.Trimesh(vertices=verts,faces=faces,process=True),'white');ball(pre+'_Water',.85,y,.385,(.17,.105,.013),'water')
  box(pre+'_Side',.98,y+.64,1.02,1.65,.065,1.95,'darktile');box(pre+'_Front',1.79,y-.39,1.02,.065,.45,1.95,'darktile');beam(pre+'_OpenStallDoor',(1.79,y-.17),(1.40,y-.17),.12,1.93,.055,'white')
 # sink counter against rear side, leave entry clear
 box(n+'_Vanity',3.5,y0+.35,.82,1.62,.52,.15,'oak')
 for j,x in enumerate([3.08,3.91]):
  ball(n+f'_Basin{j}',x,y0+.35,.93,(.29,.205,.10),'white');ball(n+f'_BasinInner{j}',x,y0+.35,1.015,(.21,.14,.016),'water');rod(n+f'_Faucet{j}',(x,y0+.16,.94),(x,y0+.16,1.15),.021,'steel_polished');rod(n+f'_Spout{j}',(x,y0+.16,1.15),(x,y0+.27,1.15),.021,'steel_polished');box(n+f'_Mirror{j}',x,y0+.095,1.51,.65,.035,.65,'mirror')
 box(n+'_Dryer',4.3,y0+2.85,1.12,.28,.16,.35,'white')
# Vending at red A: against north wall of block 108, front facing corridor, no obstruction in cross passage.
vx,vy=8.05,3.91
box('VENDING_Body',vx,vy,1.02,1.0,.81,2.04,'navy');box('VENDING_FrontFrame',vx,vy-.413,1.13,.91,.055,1.69,'ink');box('VENDING_Interior',vx-.13,vy-.448,1.15,.61,.025,1.40,'screen')
for i in range(5):
 z=.54+i*.275;box(f'VENDING_Shelf{i}',vx-.13,vy-.49,z,.61,.045,.035,'steel')
 for j in range(4):
  x=vx-.36+j*.15;material=['orange','red','green','yellow','blue','white'][(i*3+j)%6]
  if i<3:cyl(f'VENDING_Bottle{i}_{j}',x,vy-.485,z+.10,.047,.16,material,12)
  else:box(f'VENDING_Snack{i}_{j}',x,vy-.486,z+.1,.10,.045,.16,material)
box('VENDING_Glass',vx-.13,vy-.54,1.16,.63,.025,1.42,'glass');box('VENDING_Payment',vx+.35,vy-.454,1.3,.15,.04,.27,'steel');box('VENDING_Selection',vx+.35,vy-.48,1.49,.115,.02,.13,'screen');box('VENDING_Delivery',vx-.08,vy-.45,.23,.62,.06,.22,'ink');panel('VENDING_Title',(vx,vy-.447,1.94),.87,.16,plaque('ЕДА • НАПИТКИ'),0)
# Branded interior panels. Original user image is embedded into GLB.
logo=Image.open(P/'tisbi_logo.png').convert('RGB')
box('BRAND_EntrancePanel',21.25,27.12,1.21,1.95,.10,2.2,'navy');panel('BRAND_EntranceLogo',(21.25,27.181,1.27),1.55,1.55,logo,math.pi)
# Wall inside the top corridor, near machine but not across circulation.
box('BRAND_CorridorPanel',10.0,4.30,1.22,1.63,.045,2.02,'navy');panel('BRAND_CorridorLogo',(10,4.272,1.31),1.34,1.34,logo,0)
# Visible main branding on the corridor-facing side of 106.
box('BRAND_MainPanel',7.85,.493,1.27,2.08,.055,2.16,'navy');panel('BRAND_MainLogo',(7.85,.525,1.27),1.82,1.82,logo,math.pi)
# Additional seating in corridor niches, kept away from the central cross passage.
def bench(n,x,y,a=0):
 box(n+'_Seat',x,y,.46,1.42,.45,.17,'fabric',a);box(n+'_Back',x+.20*math.sin(a),y-.20*math.cos(a),.73,1.42,.12,.45,'chair',a)
 for d in [-.55,.55]:box(n+'_Leg'+str(d),x+d*math.cos(a),y+d*math.sin(a),.22,.07,.35,.4,'ink',a)
bench('CORRIDOR_BenchTop',13.5,.76,0);bench('CORRIDOR_BenchRight',18.92,22.3,math.pi/2);bench('CORRIDOR_BenchLeft',5.21,18.7,math.pi/2)
for n,x,y in [('A',6.0,1.1),('B',17.2,2.8),('C',17.5,22.7),('D',5.5,23.6),('E',21.0,29.8)]:plant('CORRIDOR_Plant'+n,x,y)
# Waypoints are actual named transform nodes, no visible marker geometry.
for n,(x,y,w,iv) in doors.items():
 iv=np.array(iv);p=np.array([x,y])-iv*.75
 if n!='ENTRANCE':S.graph.update(frame_to='WP_'+n,matrix=tf(*p,.03))
S.graph.update(frame_to='WP_Vending',matrix=tf(vx,vy-1.0,.03))
# Validate layout: 109/110 independent, a continuous 2.3m cross passage (2.15m net between wall faces).
assert RP['109'].distance(RP['110'])>2
assert POLY.is_valid and all(POLY.covers(p) for p in RP.values())
assert abs((vy+.81/2)-4.4+.075)<.04 # vending back against wall surface
# Save plan metadata and geometry in glTF Y-up.
meta={'units':'approximate metres','coordinate_convention':'plan x,y (y down); Blender (x,-y,z); glTF (x,z,y)','outline':outline,'rooms':rooms,'doors':{k:[*v[:3],list(v[3])] for k,v in doors.items()},'workstations':stations,'vending':{'center':[vx,vy],'back_wall_y':4.4},'cross_passage_m':2.3,'note':'Approximate modeled from user supplied schematic, not a surveyed building.'}
(P/'layout.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
# Keep a z-up scene for reproducible preview script; rotate entire graph for GLB convention.
# Bake each mesh in the true orientation; avoid negative-scale object hierarchies.
R=np.array([[1.,0,0,0],[0,0,1.,0],[0,1.,0,0],[0,0,0,1.]])
export=trimesh.Scene()
for n in S.graph.nodes_geometry:
 T,g=S.graph[n];mesh=S.geometry[g].copy()
 # Reflection reverses wall-facing lettering relative to a viewer; horizontal signs use original plan coordinates.
 if getattr(mesh.visual.material,'baseColorTexture',None) is not None and not n.endswith(('_Floor','_Top')):
  mesh.visual.uv[:,0]=1-mesh.visual.uv[:,0]
 # Transform vertex coordinates relative to object origin, retaining convenient local pivots.
 A=R@T;pos=A[:3,3].copy();A[:3,3]=0;mesh.apply_transform(A)
 export.add_geometry(mesh,geom_name=n,node_name=n,transform=trimesh.transformations.translation_matrix(pos))
for n in S.graph.nodes:
 if n.startswith('WP_'):
  T,_=S.graph[n];export.graph.update(frame_to=n,matrix=trimesh.transformations.translation_matrix((R@T)[:3,3]))
export.export(P/'TISBI_College.glb')
print('exported',len(S.geometry),'meshes',sum(len(g.faces) for g in S.geometry.values()),'triangles','workstations',sum(map(len,stations.values())),stations)
