"""Independent flat panels. No sample characters, motion or cached positions required."""
from pathlib import Path
import tempfile
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from threadfit import Cloth, Panel, compile_outfit

def panel(i,w=17,h=22):
    y,x=np.mgrid[0:h,0:w].astype('f')
    p=np.stack((x*.018+i*.65,x*0,1.-y*.018),axis=-1)
    return Panel(p,y==0,material='cotton')

def compare(before,after,**kw):
    left=before.step(draw=False,**kw)
    right=after.step(draw=False,**kw)
    for a,b in zip(left+before.actor.d+before.actor.stats,right+after.actor.d+after.actor.stats):
        assert a.tobytes()==b.tobytes(),float(np.max(abs(a-b)))
        assert np.isfinite(a).all()

def check(folder,fast=True):
    panels=[panel(0),panel(1)]
    paths=compile_outfit(folder,panels)
    with Cloth(*paths,accelerated=fast) as a, Cloth(*paths,accelerated=fast) as b:
        b.local_sleep(5)
        rest=panels[1].control.reshape(-1,3).copy()
        for t in range(30):
            compare(a,b,poses={1:rest+np.float32([0,.001*t,0])})
        assert b.sleeping()==(True,False), b.sleeping()
        assert a.sleeping()==(False,False)
        print('independent panels',b.sleeping())
        def settle():
            a.reset();b.reset()
            assert b.sleeping()==(False,False)
            for _ in range(15):compare(a,b,poses={1:rest})
            assert b.sleeping()==(True,True),b.sleeping()
        settle()
        compare(a,b,poses={1:rest+[0,.03,0]})
        assert b.sleeping()==(True,False)
        for _ in range(30):compare(a,b)
        for kw in [dict(air=[0,6,0]),dict(root=[0,2,0]),dict(angular=[1.,0,0]),
                   dict(capsules=[[.03,0,.8,.025,.05,0,.85,.03]]),
                   dict(streams=[[0,2,0,0,0,.8,1],[3,0,0,0,0,.4,1]])]:
            settle();compare(a,b,**kw)
            assert b.sleeping()==(False,False),kw
            for _ in range(18):compare(a,b)
        settle()
        sphere=np.float32([[.15,.07,.78,.031,.15,.07,.81,.031]])
        for _ in range(27):compare(a,b,capsules=sphere)
        assert b.sleeping()==(True,True),b.sleeping()
        sphere[:,[1,5]]=.008
        compare(a,b,capsules=sphere)
        assert b.sleeping()==(False,False)
        for _ in range(25):compare(a,b,capsules=sphere)
        compare(a,b)
        assert b.sleeping()==(False,False)
        settle()
        for c in [a,b]:c.force([0,4,0])
        compare(a,b)
        assert b.sleeping()==(False,False)
        for c in [a,b]:c.force()
        settle()
        planes=np.zeros([len(rest),4],'f');planes[:,1]=1;planes[:,3]=.001
        compare(a,b,poses={1:rest},planes={1:planes})
        assert b.sleeping()==(True,False)
        settle()
        for c in [a,b]:c.surface_policy(1,3)
        compare(a,b)
        assert b.sleeping()==(True,False)
        for _ in range(20):compare(a,b)
        b.local_sleep(0);compare(a,b)
        assert b.sleeping()==(False,False)
        for n in [-1,1,36001,2**32+8]:
            try:b.local_sleep(n)
            except ValueError:continue
            raise AssertionError('invalid quiet_steps accepted')
    # The outer's root pose is unchanged. Movement of the inner part must wake it too.
    outer=panel(0);outer.control[...,1]+=.014
    outer.parent=0
    outer.planes=np.tile(np.float32([0,1,0,.01]),(len(rest),1))
    paths=compile_outfit(folder,[panel(0),outer],stem='Stack')
    with Cloth(*paths,accelerated=fast) as a, Cloth(*paths,accelerated=fast) as b:
        b.local_sleep(4)
        for t in range(26):compare(a,b)
        assert b.sleeping()==(True,True),b.sleeping()
        compare(a,b,poses={0:panels[0].control.reshape(-1,3)+[0,.03,0]})
        assert b.sleeping()==(False,False)
        for _ in range(42):compare(a,b,air=(0,3,0))
    # Identical inputs alone are insufficient. The unsupported path must stay awake.
    dyn=panel(0,11,13)
    dyn.self_contact=True
    fallback=compile_outfit(folder,[dyn,panel(1,11,13)],stem='AlwaysActive')
    with Cloth(*fallback,accelerated=fast) as a, Cloth(*fallback,accelerated=fast) as b:
        b.local_sleep(4)
        for _ in range(24):
            compare(a,b)
            assert not b.sleeping()[0]
        assert b.sleeping()==(False,True)
        for _ in range(27):
            compare(a,b,air=(0,4,0))
            assert not b.sleeping()[0]
    # Pose changes too small to pass a visual threshold are still changes.
    with Cloth(*paths,accelerated=fast) as a, Cloth(*paths,accelerated=fast) as b:
        b.local_sleep(4)
        ref=panels[0].control.reshape(-1,3).copy()
        for _ in range(24):compare(a,b,poses={0:ref})
        assert b.sleeping()==(True,True)
        for c in [a,b]:c.discontinuity()
        compare(a,b,poses={0:ref})
        assert b.sleeping()==(False,False)
        for _ in range(24):compare(a,b,poses={0:ref})
        assert b.sleeping()==(True,True)
        ref[len(ref)//2,1]=np.float32(.000001)
        compare(a,b,poses={0:ref})
        assert b.sleeping()==(False,False)
        for step in range(60):
            compare(a,b,poses={0:ref},air=(0,3 if 5<=step<33 else 0,0))
        b.local_sleep(0)
        for _ in range(6):compare(a,b)
        assert b.sleeping()==(False,False)
    print('pose / wind / rotation / external force / capsule / support wake OK',fast)
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as root:
        check(Path(root)/'plain',False)
        check(Path(root)/'fast',True)
