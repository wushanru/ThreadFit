"""Fitted-body equivalence and worker fallback on fresh, non-character data."""
from pathlib import Path
import sys,tempfile
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from threadfit_materials import codec
from runtime.binding import Actor
from inspection.layers import build,ball

def reject(fn):
    try:fn()
    except (ValueError,RuntimeError):return
    raise AssertionError("expected rejection")

def create(folder):
    layers,tri=build(True)
    p,d=folder/'example.bytes',folder/'mesh.bytes'
    codec.write(p,layers)
    codec.write_mesh(d,[dict(part=j,n=len(a["rest"]),tri=tri[j]) for j,a in enumerate(layers)])
    for j,layer in enumerate(layers):
        layer['rest'][:,[0,2,1]].astype('<f4').tofile(folder/('unity-'+str(j)+'.bin'))
    ball(np.array([0.,-.072,.99]),.068)[0][:,[0,2,1]].astype('<f4').tofile(folder/'body.bin')
    return p,d,[x["rest"].copy() for x in layers]

def verify(folder,lib="ThreadFit"):
    p,d,poses=create(folder)
    make=lambda:Actor(name=lib,profile_file=p)
    with make() as live,make() as cache,make() as pooled,make() as other:
        for actor in (live,cache,pooled,other):actor.fitted(d)
        reject(lambda:live.reference_measure(0))
        reject(lambda:cache.reference_budget(0,[-.25]*cache.primary[0]))
        reject(lambda:cache.reference_budget(1,[.1]))
        reject(lambda:pooled.link_workers([[0,2,1,0],[1,2,1,0],[4,1,1,1]]))
        plan=[[0,3,2,1],[3,2,1,0],[5,1,1,0]]
        pooled.link_workers(plan);other.link_workers(plan)
        reject(lambda:pooled.link_workers(plan))
        reject(lambda:pooled.transition(0,[(poses[0],3)],.1))
        max_delta=0.;reacted=0
        for step in range(110):
            cloud=ball(np.array([0.,-.072+.0002*step,.99]),.068)[0]
            for actor in (live,cache,pooled,other):
                for j,r in enumerate(poses):actor.pose(j,r)
            live.reference_body(cloud);pooled.reference_body(cloud)
            for j,r in enumerate(poses):
                distances=live.reference_measure(j)
                assert np.isfinite(distances).all() and distances.max()>0
                cache.reference_budget(j,distances);other.reference_budget(j,distances)
            for a in (live,cache,pooled,other):a.step([1.,3.,0.])
            assert pooled.worker_status()==other.worker_status()==1
            for j,x in enumerate(live.x):
                np.testing.assert_array_equal(x,cache.x[j])
                np.testing.assert_array_equal(pooled.x[j],other.x[j])
                assert np.isfinite(pooled.x[j]).all()
                max_delta=max(max_delta,float(np.linalg.norm(pooled.x[j]-x,axis=1).max()))
                reacted=max(reacted,float(np.linalg.norm(x-poses[j],axis=1).max()))
        assert reacted>.0001 and max_delta<.05
        for a in (pooled,other):
            a.reset()
            a.step([0.,1.,0.])
            assert a.worker_status()!=1
        live.reference_body(None)
        reject(lambda:live.reference_measure(0))
        cache.reference_budget(0,None)
        print("PASS live vs cached travel, fallback, two pools",lib,"max pooled difference (m)",max_delta)

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:verify(Path(tmp),*sys.argv[1:])
