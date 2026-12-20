"""Adversarial tests for a group of independent garment solvers. No private assets."""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from runtime.layers import Layers

def reject(f):
    try:f()
    except (ValueError,RuntimeError):return
    raise AssertionError("An invalid contact submission succeeded")

def test_controls(lib):
    from threadfit import Panel,Cloth,compile_outfit
    from tempfile import TemporaryDirectory
    from inspection.retarget import convert
    from threadfit_materials.codec import read
    with TemporaryDirectory()as folder:
        i,j=np.mgrid[0:7,0:10]
        p=np.stack([j*.03,i*.034,j*0.],axis=-1).astype('f')
        free=(i!=0).astype('f')
        spec=Panel(p,free,bias_guard=True)
        source,mesh=compile_outfit(folder,[spec])
        profile=Path(folder)/'fewer.bytes'
        profile.write_bytes(convert(source.read_bytes(),[[[5,8]]]))
        data=read(profile)[0]
        edges=data['stretch'][0]
        assert len(edges)==6*10+7*9+2*6*9
        with Cloth(profile,mesh,accelerated=lib=='Accelerated')as cloth:
            ids,x,b=cloth.control_map(0)
            assert len(ids)==40 and len(set(ids.tolist()))==40
            assert np.array_equal(x,b) and np.array_equal(b,p.reshape(-1,3)[ids])
            reject(lambda:cloth.control_map(-1))
            reject(lambda:cloth.surface_policy(0,3,free.ravel()[:-1]))
            reject(lambda:cloth.surface_policy(0,0,free.ravel()))
            reject(lambda:cloth.surface_policy(0,4,np.full(70,np.nan)))
            reject(lambda:cloth.surface_policy(0,1,free.ravel()))
            cloth.surface_policy(0,32,free.ravel())
            flat=p.reshape(-1,3)
            for k in range(24):
                result=cloth.step(poses={0:flat},streams=np.array([[0,-3,4,0,0,0,1]],'f'))[0]
                assert np.isfinite(result).all()
                assert np.allclose(result[:10],flat[:10],rtol=0,atol=1.e-6)
            assert np.linalg.norm(result[10:]-flat[10:],axis=1).max()>.0001
            cloth.surface_policy(0)
    print('PASS control map, primary-only limits, diagonal guards, pinned row, reduced lattice',lib)

def test(lib='ThreadFit'):
    test_controls(lib)
    t=np.array([[0,1,2]],'i')
    p=np.array([[-.08,-.05,0],[.08,-.05,0],[0,.1,0]],'f')
    axis=np.array([0,0,1],'f')
    def z(h):return p+h*axis
    # The coat projects off the current lining. A scarf follows the corrected
    # coat in this very step, even when bindings and submissions are permuted.
    with Layers(3,name=lib) as g:
        for j in range(3):g.panel(j,3,t,max_push=.025)
        g.contact(1,2,gap=.003,search=.033)
        g.contact(0,2,gap=.001,search=.033)
        g.contact(0,1,gap=.004,search=.033)
        reject(lambda:g.contact(1,0,gap=.002,search=.01))
        reject(lambda:g.contact(1,2,gap=.003,search=.033))
        g.begin(90)
        reject(lambda:g.put(0,89,p))
        reject(lambda:g.put(1,90,p))
        g.put(2,90,z(-.003),axis)
        g.put(0,90,z(.002))
        reject(lambda:g.put(0,90,p))
        reject(lambda:g.solve())
        reject(lambda:g.read(2))
        g.put(1,90,z(-.005),axis)
        report=g.solve()
        assert report['ok'] and report['moved']==6,report
        assert np.allclose(g.read(0),z(.002))
        assert np.allclose(g.read(1),z(.006))
        assert np.allclose(g.read(2),z(.009))
        assert report['pairs']['1>2']['before']>0
        saved=g.read(2)
        reject(lambda:g.begin(90))
        reject(lambda:g.solve())
        g.begin(91)
        reject(lambda:g.read(2))
        for i,v in enumerate([z(-.02),z(-.001),z(.02)]):g.put(i,91,v,axis)
        r=g.solve()
        assert r['ok'] and r['moved']==0 and np.array_equal(g.read(2),z(.02))
        assert np.array_equal(saved,z(.009)) or np.allclose(saved,z(.009))
        g.reset()
        g.begin(0)
        reject(lambda:g.put(0,0,[[0,np.nan,1]]*3))
        reject(lambda:g.put(1,0,p,[0.,0.,0.]))
        reject(lambda:g.panel(1,3,t))
    reject(lambda:g.begin(1))
    # A soft-body inner source is committed first. A second independent
    # solver gets planes from the corrected surface before its own step.
    with Layers(3,name=lib) as g:
        for j in range(3):g.panel(j,3,t,max_push=.025)
        g.contact(0,1,gap=.004,search=.033)
        g.contact(1,2,gap=.003,search=.033)
        g.begin(12)
        reject(lambda:g.planes(2,12,p,axis))
        g.put(0,12,z(.002))
        reject(lambda:g.planes(1,11,p,axis))
        x=g.planes(1,12,p,axis)
        assert np.allclose(x[:,:3],axis) and np.allclose(x[:,3],-.006)
        g.put(1,12,z(-.001),axis)
        x=g.planes(2,12,z(.014),axis,padding=.002)
        assert np.allclose(x[:,3],.003),x
        samples=np.vstack([p.mean(axis=0),p[0]+[1,0,0]])
        u=g.planes(2,12,samples,axis,reach=.09)
        assert np.allclose(u[:,3],[-.009,.09]),u
        reject(lambda:g.planes(2,12,p,axis,offset=p*np.nan))
        g.put(2,12,z(.023),axis)
        r=g.solve()
        assert r['ok'] and np.allclose(g.read(1),z(.006))
        assert np.allclose(g.read(2),z(.023))
    # A second parent must never spend the full budget again.
    with Layers(3,name=lib) as g:
        for i in range(3):g.panel(i,3,t,max_push=.01)
        g.contact(0,2,gap=.002,search=.06)
        g.contact(1,2,gap=.003,search=.06)
        g.begin(1)
        for i,v in enumerate([z(.006),z(.017),p]):g.put(i,1,v,axis)
        r=g.solve()
        assert not r['ok'] and r['pairs']['1>2']['after']>0,r
        assert np.allclose(g.read(2),z(.01)),r
        assert .00999<r['pairs']['1>2']['remaining']<.01001,r
    # An edge crossing with no projected vertex contained by the other face.
    a=np.array([[-.07,-.01,0],[.07,0,0],[-.07,.01,0]],'f')
    b=np.array([[-.01,-.07,-.008],[0,.07,-.008],[.01,-.07,-.008]],'f')
    with Layers(2,name=lib) as g:
        g.panel(0,3,t)
        g.panel(1,3,t,movable=[0,0,0])
        g.contact(0,1,gap=.002,search=.04)
        g.begin(1);g.put(0,1,a);g.put(1,1,b,axis)
        r=g.solve()
        assert not r['ok'] and r['pairs']['0>1']['edge'] and r['pairs']['0>1']['blocked']
        assert np.array_equal(g.read(1),b)
    # UV twins move together but a separate island need not move.
    with Layers(2,name=lib) as g:
        g.panel(0,3,t)
        reject(lambda:g.panel(1,3,t,weld=[1,2,2]))
        g.panel(1,5,t,weld=[0,1,2,0,4],max_push=.018)
        g.contact(0,1,gap=.002,search=.02)
        g.begin(1);g.put(0,1,p)
        x=np.vstack([z(-.005),z(-.005)[0],z(-.005)[0]])
        g.put(1,1,x,axis)
        r=g.solve();u=g.read(1)
        assert r['ok'] and np.array_equal(u[0],u[3]) and np.array_equal(u[4],x[4]),r
    # Degenerate geometry must not silently pass the in-band check.
    with Layers(2,name=lib) as g:
        for i in [0,1]:g.panel(i,3,t)
        g.contact(0,1);g.begin(5);g.put(1,5,p,axis);g.put(0,5,p*0)
        r=g.solve()
        assert not r['ok'] and r['degenerate']>0
    print('PASS layer order, time, stale input, limits, pins, live support, edge crossing, seams, degenerate',lib)

if __name__=='__main__':test(*sys.argv[1:])
