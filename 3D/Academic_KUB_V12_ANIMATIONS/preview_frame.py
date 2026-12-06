"""Sample one actual animation frame into a temporary static GLB for rendering."""
from build_v12 import GLB, blend
import numpy as np,sys
from pathlib import Path
src=Path(sys.argv[1]); t=float(sys.argv[2]); out=Path(sys.argv[3]); g=GLB(src)
for ch in g.d['animations'][0]['channels']:
 s=g.d['animations'][0]['samplers'][ch['sampler']]; ts=g.acc(s['input']).ravel(); vals=g.acc(s['output']); j=np.clip(np.searchsorted(ts,t,side='right'),1,len(ts)-1);u=np.clip((t-ts[j-1])/(ts[j]-ts[j-1]),0,1);v=blend(vals[j-1],vals[j],u);node=g.d['nodes'][ch['target']['node']];node[ch['target']['path']]=v.tolist()
g.d['animations']=[];g.save(out)
