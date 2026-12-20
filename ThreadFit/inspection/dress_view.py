"""Make a self-contained, full float32 WebGL inspection page from two measured runs."""
import numpy as np
from pathlib import Path
import base64,gzip,json,sys

def build(a,b,output):
    x,y=[np.load(f/'motion.npz',allow_pickle=False) for f in (a,b)]
    traces=[json.loads((d/'case.json').read_text('utf8')) for d in (a,b)]
    if traces[0]['coupled'] or not traces[1]['coupled']:raise ValueError('Use --finish-only first, then the coupled run')
    n=len(x['x0'])
    if n!=300 or traces[0]['layout']!=traces[1]['layout']:raise ValueError('Expected both standard runs')
    for key in ['variant','reduced','probe','accelerated','controls','frames']:
        if traces[0].get(key)!=traces[1].get(key):raise ValueError('Different '+key)
    for key in ['caps','pose','x0','f0','f1','f2','f3','free1','free2','free3']:
        if not np.array_equal(x[key],y[key]):raise ValueError('Mismatched inputs '+key)
    stages=[(0,0),(0,1),(0,2),(1,1),(1,2)]
    raw=bytearray()
    def store(v,ty):
        if len(raw)%4:raw.extend(b'\0'*(4-(len(raw)%4)))
        start=len(raw);raw.extend(np.ascontiguousarray(v,ty).tobytes())
        return [start,int(np.size(v))]
    parts=[]
    for k in range(4):
        key='x'+str(k)
        z=x[key];f=x['f'+str(k)]
        if k and not np.array_equal(z[:,0],y[key][:,0]):raise ValueError('Different skin guides')
        count=z.shape[-2];assert count<=65535
        positions=[store(z,'<f4')] if k==0 else [store((x,y)[m][key][:,j],'<f4') for m,j in stages]
        parts.append(dict(n=count,pos=positions,faces=store(f,'<u2'),
             shape=[0,0]if not k else traces[0]['layout'][k-1]))
    markers=[np.load(d/'hits.npy',allow_pickle=False)for d in (a,b)]
    hits=[];totals=[]
    for m,j in stages:
        h=markers[m];g=h[h[:,1]==j][:,[0,2,3,4,5]]
        assert g.shape[0]==int(np.loadtxt([a,b][m]/'intersections.csv',skiprows=1,delimiter=',')[j::3,2:].sum())
        hits.append(store(g,'<u2'))
        totals.append(int(len(np.unique(g[:,0]))))
    info=dict(parts=parts,hits=hits,counts=totals,frames=n,
        angular=store(y['pose'],'<f4'),size=len(raw))
    tmpl=Path(__file__).with_name('dress_view.html').read_text('utf8')
    html=tmpl.replace('__META__',json.dumps(info,separators=(',',':'))).replace('__TRACE__',base64.b64encode(gzip.compress(raw,compresslevel=4,mtime=0)).decode('ascii'))
    with output.open('x',encoding='utf-8',newline='\n')as f:f.write(html)
    print('Wrote',output.name,output.stat().st_size,totals)
if __name__=='__main__':build(*map(Path,sys.argv[1:]))
