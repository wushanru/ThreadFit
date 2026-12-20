"""Make a standalone local inspector from final animated triangle meshes.

Input is a list of plain dicts with label and layers. Each layer has name, x
(n,3) in metres, Z-up, and tri (m,3) with zero-based vertex indices. Optional
color is #RRGGBB. Optional case keys: note, axis (0,1,2), at (metres).
The HTML contains all supplied geometry; keep it as private as its input.
"""
from pathlib import Path
import argparse, json, re, base64, zlib, hashlib
import numpy as np

def build(cases,dest,title='衣片截面'):
    blobs={}; data=[]
    def blob(x):
        b=x.tobytes('C')
        key=hashlib.sha256(b).hexdigest()
        if key not in blobs: blobs[key]=base64.b64encode(zlib.compress(b,5)).decode('ascii')
        return key
    for case in cases:
        layers=[]
        for k,layer in enumerate(case['layers']):
            x=np.asarray(layer['x'],dtype='<f4')
            t=np.asarray(layer['tri'])
            if x.ndim!=2 or x.shape[1]!=3 or not len(x) or not np.isfinite(x).all():
                raise ValueError('finite m x 3 positions required')
            if t.ndim!=2 or t.shape[1]!=3 or not t.size or t.dtype.kind not in 'ui' or t.min()<0 or t.max()>=len(x):
                raise ValueError('expected zero-based triangles')
            c=layer.get('color',('#696d71','#287891','#c24426','#158064','#9258a6','#9b6510')[k%6])
            if not re.fullmatch('#[a-fA-F0-9]{6}',c):raise ValueError('color should be #RRGGBB')
            bound=x[t.ravel()]
            layers.append(dict(name=str(layer['name']),color=c,pos=blob(x),idx=blob(t.astype('<u4')),
                               low=bound.min(0).tolist(),high=bound.max(0).tolist()))
        if not layers:raise ValueError('empty case')
        axis=int(case.get('axis',0));at=float(case.get('at',0))
        if not (axis in (0,1,2) and np.isfinite(at)):raise ValueError('bad cutting plane')
        data.append(dict(label=str(case['label']),note=str(case.get('note','')),layers=layers,axis=axis,at=at))
    if not data:raise ValueError('no cases')
    j=json.dumps(dict(title=str(title),data=data,blobs=blobs),ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    source=Path(__file__).with_name('probe_mesh.html').read_text(encoding='utf8')
    dest=Path(dest)
    dest.write_text(source.replace('__PAYLOAD__',j),encoding='utf8')
    return dest.stat().st_size

def main():
    p=argparse.ArgumentParser()
    p.add_argument('output',type=Path)
    p.add_argument('npz',nargs='+',type=Path,help='labels (unicode), x0, f0, x1, f1, ...')
    args=p.parse_args()
    cases=[]
    for fn in args.npz:
        with np.load(fn,allow_pickle=False) as z:
            labels=z['labels']
            if labels.ndim!=1 or labels.dtype.kind!='U':raise ValueError('expected a Unicode label per layer')
            cases.append(dict(label=fn.stem,layers=[dict(name=n,x=z['x'+str(k)],tri=z['f'+str(k)]) for k,n in enumerate(labels)]))
    print(build(cases,args.output),'bytes. Private output includes input geometry.')
if __name__=='__main__':main()
