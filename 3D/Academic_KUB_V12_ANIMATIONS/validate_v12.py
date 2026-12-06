from build_v12 import GLB, ROLES, NEW, OUT, DURATION
from pathlib import Path
import numpy as np, json, trimesh
P=Path(__file__).parent
report={}
for name in ['office_demo','office_runtime']:
 g=GLB(P/(name+'.glb')); d=g.d; seen=set(); stack=list(d['scenes'][d.get('scene',0)]['nodes'])
 while stack:
  i=stack.pop();assert 0<=i<len(d['nodes']);assert i not in seen,('Duplicate/cycle',i);seen.add(i);stack.extend(d['nodes'][i].get('children',[]))
 assert g.names['Roof_V10'] not in seen
 for role in ROLES:assert g.names['Agent_'+role] in seen
 durations={}; channels=0
 for anim in d['animations']:
  assert anim['name'] not in durations
  ends=[];targets=set()
  for ch in anim['channels']:
   node=ch['target']['node'];path=ch['target']['path'];assert node in seen and (node,path) not in targets;targets.add((node,path));sm=anim['samplers'][ch['sampler']];t=g.acc(sm['input']).ravel();v=g.acc(sm['output']);assert len(t)==len(v) and np.isfinite(v).all() and np.all(np.diff(t)>0);assert t[0]>=0
   if path=='rotation':assert np.max(np.abs(np.linalg.norm(v,axis=1)-1))<1e-5
   ends.append(float(t[-1]));channels+=1
  durations[anim['name']]=max(ends)
 if name=='office_runtime':
  assert len(durations)==97
  for role in ROLES:
   for a in NEW:assert 'Agent_'+role+'_'+a in durations
 else:
  assert len(durations)==1 and max(durations.values())==DURATION
  for ch in d['animations'][0]['channels']:
   sm=d['animations'][0]['samplers'][ch['sampler']];v=g.acc(sm['output']);path=ch['target']['path'];node=d['nodes'][ch['target']['node']]['name'];
   if node in ['Agent_'+r for r in ROLES] and path=='translation':assert np.allclose(v[0],v[-1],atol=1e-5)
   if node in ['Agent_'+r for r in ROLES] and path=='rotation':assert abs(np.dot(v[0],v[-1]))>.999
 scene=trimesh.load(P/(name+'.glb'),force='scene');tris=sum(len(scene.geometry[scene.graph[n][1]].faces) for n in scene.graph.nodes_geometry)
 report[name]={'active_nodes':len(seen),'triangles_including_instances':tris,'animation_clips':len(durations),'animation_channels':channels,'duration_seconds':durations,'roof_reachable':False,'trimesh_import':True,'agent_roots':ROLES}
print(json.dumps({k:{a:b for a,b in v.items() if a!='duration_seconds'} for k,v in report.items()},indent=2));(P/'validation.json').write_text(json.dumps(report,indent=2))
