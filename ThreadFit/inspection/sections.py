"""Measure winding reversals in Z-up, ordered, closed bands in rest space.

Do not interpret this score as a collision count or a motion measurement.
Requires a meaningful axis inside the ring. An arbitrary open jacket is not a band.
Only the requested ring positions (rounded to 0.01 mm) are embedded in the HTML.
"""
import argparse, json, sys
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from threadfit_materials import codec
def measure(ring,tolerance_m=.00001):
    v=np.asarray(ring,dtype=np.float64)
    if v.ndim!=2 or len(v)<3 or v.shape[1]!=3 or not np.isfinite(v).all():
        raise ValueError('need at least three finite XYZ positions')
    rel=v[:,:2]-v[:,:2].mean(axis=0)
    d=np.roll(v,-1,axis=0)-v
    rho=np.linalg.norm(rel,axis=1)
    if rho.min()<1.e-6:raise ValueError('ill-defined centre')
    tang=(rel[:,0]*d[:,1]-rel[:,1]*d[:,0])/rho
    if abs(tang.sum())<1.e-5:raise ValueError('ill-defined winding')
    rev=tang*np.sign(tang.sum()) < -tolerance_m
    return dict(groups=int(np.sum(rev & ~np.roll(rev,1))),back=np.flatnonzero(rev).tolist(),
                perimeter=float(np.linalg.norm(d,axis=1).sum()),planar=float(np.linalg.norm(d[:,:2],axis=1).sum()),
                points=np.round(rel*1000,2).tolist())
def extract(file,layer,label):
    part=codec.read(Path(file))[int(layer)]
    if not part.get('band'):raise ValueError('No ordered band. Provide topology from your exporter.')
    first,rows,n,stride,*_=part['band']
    start=int(first);size=int(rows*n*stride)
    data=part['bind'][start:start+size].reshape(rows,n*stride,3)
    rings=[measure(x) for x in data]
    return dict(title=label,units=int(n),stride=int(stride),points=int(len(part['rest'])),rings=rings)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('output',type=Path)
    p.add_argument('--band',nargs=3,action='append',metavar=('FILE','LAYER','LABEL'),required=True)
    args=p.parse_args()
    result=[extract(*b) for b in args.band]
    for b in result:
        counts=[r['groups'] for r in b['rings']]
        print(b['title'],len(counts),min(counts),max(counts),round(b['rings'][-1]['perimeter'],4))
    content=json.dumps(result,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    args.output.write_text((HERE/'sections.html').read_text('utf-8').replace('__DATA__',content),'utf8')
if __name__=='__main__':main()
