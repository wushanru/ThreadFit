"""Local sleep cost. Python step with fresh pose packets and CPU display positions.
No GPU drawing, baking, pose generation, timing of comparisons or file IO.
"""
from pathlib import Path
import sys,tempfile,json,time
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from inspection.test_sleep import panel
from threadfit import Cloth,compile_outfit

def run(folder,n,active,frames=360,rounds=2,reverse=False):
    parts=[panel(i) for i in range(n)]
    paths=compile_outfit(folder,parts,stem=f'panels{n}active{active}')
    base=[p.control.reshape(-1,3) for p in parts]
    values=np.empty((2,rounds*frames),np.float64)
    for r in range(rounds):
        with Cloth(*paths) as a,Cloth(*paths) as b:
            b.local_sleep(8)
            cloth=(a,b);seq=[0,1]
            for t in range(-60,frames):
                # Identical pose bytes for quiet parts. Continuous travel for the others.
                poses={k:(x+np.float32([0,.00072*(t+60),0]) if k<active else x) for k,x in enumerate(base)}
                if (t+r+int(reverse))%2:seq=[1,0]
                else:seq=[0,1]
                for k in seq:
                    start=time.perf_counter_ns()
                    cloth[k].step(poses=poses,draw=False)
                    delta=time.perf_counter_ns()-start
                    if t>=0:values[k,r*frames+t]=delta/1e6
                if t%15==0:
                    if t>=0:
                        assert b.sleeping()==tuple(i>=active for i in range(n))
                    assert all(i.tobytes()==j.tobytes() for i,j in zip(a.actor.x,b.actor.x))
    stats=np.percentile(values,[50,95,99],axis=1).T
    return dict(parts=n,moving=active,asleep=n-active,n=values.shape[1],
      median_ms=stats[:,0].round(5).tolist(),p95_ms=stats[:,1].round(5).tolist(),
      p99_ms=stats[:,2].round(5).tolist())
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        for n,m in [(1,1),(2,1),(6,6),(6,1),(6,0)]:
            print(json.dumps(run(Path(tmp),n,m)),flush=True)
