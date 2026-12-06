# Compact the already isolated character GLBs, retaining their animation samples.
import copy, json, struct
from pathlib import Path
P=Path(__file__).resolve().parent

def compact(path):
 raw=path.read_bytes();n=struct.unpack_from('<I',raw,12)[0];j=json.loads(raw[20:20+n]);b=raw[28+n:];o=copy.deepcopy(j);roots=j['scenes'][0]['nodes'];ids=[]
 def visit(i):
  if i in ids:return
  ids.append(i)
  for k in j['nodes'][i].get('children',[]):visit(k)
 for i in roots:visit(i)
 maps={}
 def subset(key,indices):
  ids=sorted(set(indices));maps[key]={v:i for i,v in enumerate(ids)};o[key]=[copy.deepcopy(j[key][i]) for i in ids];return maps[key]
 nm=subset('nodes',ids);o['scenes']=[{'nodes':[nm[i] for i in roots]}];o['scene']=0
 mm=subset('meshes',[n['mesh'] for n in o['nodes'] if 'mesh'in n]);
 for n in o['nodes']:
  if 'children'in n:n['children']=[nm[i] for i in n['children']]
  if 'mesh'in n:n['mesh']=mm[n['mesh']]
 for a in o['animations']:
  for c in a['channels']:c['target']['node']=nm[c['target']['node']]
 ps=[p for m in o['meshes'] for p in m['primitives']]
 matmap=subset('materials',[p['material'] for p in ps if 'material'in p]);assert not any(k.endswith('Texture') for m in o['materials'] for d in (m,m.get('pbrMetallicRoughness',{})) for k in d)
 accids=[i for p in ps for i in list(p['attributes'].values())+([p['indices']] if 'indices'in p else [])]+[s[k] for a in o['animations'] for s in a['samplers'] for k in ('input','output')]
 am=subset('accessors',accids);vm=subset('bufferViews',[a['bufferView'] for a in o['accessors']]);assert not any('sparse'in a for a in o['accessors'])
 for p in ps:
  p['attributes']={k:am[v] for k,v in p['attributes'].items()}
  if 'indices'in p:p['indices']=am[p['indices']]
  if 'material'in p:p['material']=matmap[p['material']]
 for a in o['animations']:
  for s in a['samplers']:
   for k in ('input','output'):s[k]=am[s[k]]
 for a in o['accessors']:a['bufferView']=vm[a['bufferView']]
 data=bytearray()
 for v in o['bufferViews']:
  start=v.get('byteOffset',0);data.extend(b'\0'*(-len(data)%4));v['byteOffset']=len(data);data.extend(b[start:start+v['byteLength']])
 for key in ['textures','images','samplers']:o.pop(key,None)
 o['buffers']=[{'byteLength':len(data)}];a=json.dumps(o,separators=(',',':'),ensure_ascii=False).encode();a+=b' '*(-len(a)%4);data+=b'\0'*(-len(data)%4);path.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(a)+len(data))+struct.pack('<I4s',len(a),b'JSON')+a+struct.pack('<I4s',len(data),b'BIN\0')+data)
for f in (P/'characters').glob('*.glb'):compact(f);print(f.name,f.stat().st_size)
