"""Regression on a free hem brushing a moving rounded prop. No animation cache."""
from pathlib import Path
import sys, tempfile
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from runtime.binding import Actor
from threadfit_materials import codec

def patch(div=1,r=.086):
    y,x=np.mgrid[0:13,0:17]
    ref=np.stack([.022*(x-8),np.zeros_like(x),.84-.022*(y-6)],axis=-1).astype('f')
    a=codec.panel(ref,pin=y>0,reach=r)
    j,i=np.mgrid[:12*div+1,:16*div+1]
    a['driver']=(y*div*i.shape[1]+x*div).ravel()
    a['skin']=codec.sample_grid(x.shape,np.stack((i/(16*div),j/(12*div)),-1).reshape(-1,2))
    a['bind']=np.stack([.022*(i/div-8),0.*i,.84-.022*(j/div-6)],axis=-1).reshape(-1,3).astype('f')
    return a

def norm(p):return np.linalg.norm(p,axis=-1)
def run(dll,sign=1,side=1,arm=.039,r=.086,speed=.0038,x0=.146,sub=3,div=1,guard=True,cluster=False):
    a=patch(div,r)
    with tempfile.TemporaryDirectory() as fold:
        path=Path(fold)/'panel.bytes'
        codec.write(path,[a])
        hist=[];dense=[];gap=[];counts=[]
        with Actor(profile_file=path,name=dll,sub=sub) as actor:
            if guard:
                actor.capsule_limits(0)
            for j in range(int(.191/speed)+41):
                tip=np.array([side*x0,sign*(-.073+j*speed),.84],'f')
                b=tip+np.array([side*.036,sign*.004,.042],'f')
                shape=np.r_[tip,arm,b,arm].astype('f').reshape(1,8)
                if cluster:
                    near=np.array([[-.25,.09,.84,.03,.25,.09,.84,.03]],'f')
                    shape=np.concatenate([np.repeat(near,20,axis=0),shape])
                actor.pose(0,a['bind'])
                actor.step([0,0,0],colliders=shape)
                hist.append(actor.controls(0).copy());dense.append(actor.x[0].copy())
                counts.append(actor.stats[0].copy())
                d=np.concatenate((hist[-1],dense[-1]))-tip;axis=b-tip
                depth=norm(d-np.outer((d@axis/(axis@axis)).clip(0,1),axis))-arm-a['clearance']
                gap.append(depth.min())
        hist=np.array(hist);dense=np.array(dense)
        travel=norm(hist-a['rest'])
        ids=a['rim'][:,[1,3]]
        length=norm(hist[:,:,None,:]-hist[:,ids,:])
        surface=dense.reshape(len(hist),12*div+1,16*div+1,3)
        out=dict(travel=travel.max()*1000,display=norm(dense-a['bind']).max()*1000,
           step=norm(np.diff(dense,axis=0)).max()*1000,recovery=travel[-1].max()*1000,
           gap=min(gap)*1000,stretch=length.max()/.022,
           surface=max(norm(np.diff(surface,axis=k)).max() for k in [1,2])*div/.022,
           infeasible=np.sum(np.array(counts)[:,15]),pairs=np.max(np.array(counts)[:,19]),substeps=np.max(np.array(counts)[:,20]))
        return {k:round(float(v),5) for k,v in out.items()}

if __name__=='__main__':
    dll=sys.argv[1] if len(sys.argv)>1 else 'ThreadFit'
    base=run(dll,guard=False)
    print('disabled',base)
    for div in [1,3]:
        cases=[dict(speed=s,x0=x)for s in [.0019,.0038,.008,.014,.028]for x in [.146,.156,.17,.182]]
        cases.extend([dict(sign=-1),dict(side=-1),dict(sign=-1,side=-1)])
        results=[run(dll,div=div,**kw)for kw in cases]
        print('grid',div,{k:max(q[k]for q in results)for k in results[0]},min(q['gap']for q in results))
        for q in results:
            assert q['travel']<=86.1 and q['display']<=86.1 and q['gap']>=-.05,q
            assert q['stretch']<1.12 and q['surface']<1.16 and q['recovery']<15,q
            assert not q['infeasible'] and q['step']<60,q
        assert max(q['substeps'] for q in results)>3
    bad=run(dll,r=.01)
    assert bad['infeasible']>0,bad
    print('conflicting',bad)
    many=run(dll,cluster=True,guard=False)
    print('overlapping broad phase',many)
    assert many['pairs']>3*13*17,many
    print('PASS')
