"""End-to-end contact example for mismatched panels. Z-up input, SI units.
Export all evaluated frames so the mesh inspection pass can run independently.
"""
from pathlib import Path
import numpy as np
import sys,json,time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from runtime.binding import Actor
from runtime.surfaces import LayerPair
from threadfit_materials import codec
from threadfit_materials.pattern import link_pattern

def mesh(rows,cols):
    q=np.arange(rows*cols,dtype=np.int32).reshape(rows,cols)
    i=q[:-1,:-1].ravel()
    return np.concatenate([np.stack([i,i+1,i+cols],1),np.stack([i+cols+1,i+cols,i+1],1)])

def build(protected):
    layers=[];triangles=[]
    dims=[(12,10),(14,13),(11,11)]
    for k,(rows,cols) in enumerate(dims):
        y,x=np.mgrid[:rows,:cols]
        xyz=np.stack((.39*(x/(cols-1)-.5),0*x+.008+k*.013,1.23-.43*y/(rows-1)),-1).astype('f')
        a=codec.panel(xyz,pin=np.clip(y*.85,0,1),rho=[.21,.16,.09][k],
                      reach=[.05,.08,.108][k],exposure=[.14,.32,.48][k],return_k=[80.,47.,30.][k],damp=6.5)
        a['clearance']=.005
        layers.append(a);triangles.append(mesh(rows,cols))
        if k and protected:
            # Same flat chart in metres on the two panels. Do not use unrelated texture UVs.
            layers[k],report=link_pattern(layers,k-1,k,triangles[k-1],
                inner_uv=layers[k-1]['bind'][:,[0,2]],control_uv=a['rest'][:,[0,2]],
                display_uv=a['bind'][:,[0,2]],normal=[0,1,0],clearance_m=.006)
            assert report['controls']==len(a['rest']) and report['display']==len(a['bind'])
    return layers,triangles

def ball(c,r,steps=24):
    v,u=np.mgrid[0:13,0:steps+1];u=u*2*np.pi/steps;v=v*np.pi/12
    return (np.stack((np.sin(v)*np.cos(u),np.sin(v)*np.sin(u),np.cos(v)),-1).reshape(-1,3)*r+c).astype('f'),mesh(13,steps+1)

def trial(root,core='ThreadFit',surface=None,frames=240):
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    garments=[]
    for j in range(2):
        panels,tri=build(j)
        p=root/('with-links.bytes' if j else 'without-links.bytes')
        codec.write(p,panels)
        garments.append(Actor(profile_file=p,name=core,sub=4))
    x=garments[1].x
    pairs={(i,j):LayerPair(len(x[i]),tri[i],len(x[j]),tri[j],name=surface or core)
           for i,j in [(0,1),(0,2),(1,2)]}
    dirs={i:np.broadcast_to(np.array([0.,1.,0.],'f'),x[i].shape) for i in [1,2]}
    weight={i:np.clip((1.23-x[i][:,2])/.04,0,1)for i in [1,2]}
    w=np.array([[0,0,0],[.7,-4,0],[.3,-8.,.7],[4.,-3.,.1],[0.,5.,0.],[-2.,7.,.2],[0.,0.,0.],[0.,0.,0.]])
    curve=np.array([0,28,61,91,129,160,200,240])
    seq={str(i):[]for i in range(4)}
    costs=[];reports=[]
    try:
        for k in range(frames):
            wind=[np.interp(k,curve,h)for h in w.T]
            # One moving sphere in the trunk region. The pose holds the top.
            c=np.array([np.interp(k,curve,[-.09,-.06,0,.08,.09,0,-.07,-.09]),
                        np.interp(k,curve,[-.114,-.108,-.084,-.097,-.108,-.092,-.107,-.114]),1.03])
            r=.108
            caps=np.array([[*c,r,*c,r]],'f')
            for actor in garments:actor.step(wind,colliders=caps)
            s,t=ball(c,r)
            a=[p.copy()for p in x]
            start=time.perf_counter_ns()
            out=[]
            for (i,j),solver in pairs.items():
                a[j],st=solver.project(a[i],a[j],dirs[j],gap=.0020,search=.025,
                    slope=.085,passes=1,smooth=4,movable=weight[j])
                out.append(st)
            costs.append((time.perf_counter_ns()-start)*1.e-6)
            reports.append(out)
            for i in range(3):
                seq[str(i)].append(np.stack((garments[0].x[i],x[i],a[i])))
            seq['3'].append(s)
    finally:
        for p in pairs.values():p.close()
        for p in garments:p.close()
    np.savez(root/'trace.npz',**{'x'+n:np.array(e)for n,e in seq.items()},
             **{'f'+str(i):q for i,q in enumerate(tri+[t])})
    (root/'events.json').write_text(json.dumps(dict(cost=costs,stats=reports)),'utf8')
    x=np.array(costs)[10:]
    print('Finish only ms, incl. Python wrapper',np.round([x.mean(),*np.percentile(x,[50,95,99,100])],3))
if __name__=='__main__': trial(*sys.argv[1:])
