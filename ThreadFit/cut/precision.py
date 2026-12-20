from pathlib import Path
import json,sys,os
import numpy as np

def read(key):
    xy=OUT/key
    meta=json.loads(xy.with_suffix('.json').read_text())
    raw=xy.with_suffix('.bin').read_bytes()
    def fetch(span,type='i4',n=1):
        a,l=span
        return np.frombuffer(raw,type,offset=a,count=l).reshape(-1,n)
    for fr in meta['frames']:
        if 'start' in fr:
            uv,t,p,e,f=fr['start']
            uv=fetch(uv,'f4',2);tri=fetch(t,'i4',3);pid=fetch(p).ravel();border=fetch(e,'i4',2);fixed=fetch(f).ravel()
        x=fetch(fr['data'],'f4',3)
        assert np.isfinite(x).all() and len(x)==len(pid)==len(uv)
        yield meta['metadata']['u'],fr,x,uv,tri,pid,border,fixed

def bvh(x,t,parts):
    from mathutils.bvhtree import BVHTree
    tree=BVHTree.FromPolygons(x.tolist(),t.tolist(),all_triangles=True,epsilon=0.)
    overlaps=np.asarray(tree.overlap(tree),dtype='i4')
    if not len(overlaps):return (0,0)
    a,b=overlaps.T
    j=a<b;a=a[j];b=b[j]
    diff=(t[a,:,None]!=t[b,None,:]).all((1,2))
    count=int(np.count_nonzero(diff))
    cross=int(np.count_nonzero(parts[t[a,0]]!=parts[t[b,0]]))
    return count-cross,cross
def cylinder(x,t,u):
    if not u.get('rod'):return None
    p=x[t,1:].astype('f8')-np.array([u['ry'],u['rz']])
    assert np.max(abs(x[:,0]-u['rx']))<=u.get('half',.96)
    b=np.roll(p,1,axis=1);d=b-p;k=np.clip(-(d*p).sum(-1)/np.maximum(1e-22,(d*d).sum(-1)),0,1)
    dist=np.linalg.norm(p+d*k[...,None],axis=-1).min(-1)
    s=p[...,0]*b[...,1]-p[...,1]*b[...,0]
    dist[(s.min(-1)>0)|(s.max(-1)<0)]=0
    return float((dist.min()-u['rad'])*1e3)
def check(key):
    rows=[];shared=0
    for u,fr,x,uv,t,pid,e,f in read(key):
        a,b=bvh(x,t,pid)
        d=cylinder(x,t,u)
        rows.append([fr['fr'],a,b,d,fr['stats'][6],fr['stats'][2],fr['stats'][0]])
    summary=dict(frames=len(rows),integrity=max(abs(r[-1]-rows[0][-1]) for r in rows),
        stretch=max(r[5] for r in rows),selfHitFrames=sum(r[1]>0 for r in rows),across=sum(r[2]>0 for r in rows),peak=max(r[1]+r[2] for r in rows))
    if u.get('rod'):
        summary.update(worstRod=min(r[3] for r in rows),rodHit=sum(r[3]<0 for r in rows),lastRod=max((r[0] for r in rows if r[4]),default=None))
    if key=='cut4-0' and u.get('rod') and (OUT/'cut4-1.bin').exists():
        for f,g in zip(read(key),read('cut4-1')):
            if np.array_equal(f[2],g[2]):shared+=1
            else:break
        summary['noRodIdentical']=shared
    path=OUT/(key+'.audit.json')
    path.write_text(json.dumps(dict(summary=summary,rows=rows)))
    print('QA',key,summary,flush=True)
OUT=Path(os.environ.get('THREADFIT_RESULTS','.'))
if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:]
    OUT=Path(args[0])
    n=16 if '--full' in args else 2
    failed=[]
    for i in range(n):
        key='cut4-'+str(i)
        check(key)
        rep=json.loads((OUT/(key+'.audit.json')).read_text())['summary']
        meta=json.loads((OUT/(key+'.json')).read_text())
        if not (0<meta['metadata']['first']<=meta['metadata']['split']<24 and 
            len(meta['frames'][-1]['r'])==2 and not rep['selfHitFrames'] and not rep['across'] and 
            not rep.get('rodHit',0) and rep['stretch']<.065 and rep['integrity']<1.e-6):failed.append(key)
        if i<2:
            h=sorted(r['zmax'] for r in meta['frames'][-1]['r'])
            assert h[0]<.2 and (h[1]>.98 if i==0 else h[1]<.2),h
            assert all(not np.any(k[-1]) for k in read(key))
        if i==0:
            assert rep['noRodIdentical']==meta['metadata']['bounds'] and rep['lastRod']>=rep['frames']-3
    if failed:raise ValueError('Failed t=frame/60 samples '+str(failed))
    print('PASS',n,'free cut and impact cases')
