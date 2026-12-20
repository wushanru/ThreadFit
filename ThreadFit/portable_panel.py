"""Minimal stand-alone example for a developer's own hanging garment panel.
Plain rectangular topology, metres, Z up. No bundled model or recorded motion.
"""
from pathlib import Path
from contextlib import ExitStack
import ctypes as C
import argparse
from hashlib import sha256
import json,math
import numpy as np
from threadfit_materials import compile_panel,names,codec
from threadfit_wardrobe import Outfit,Crowd,View
from threadfit_wardrobe.lod import load_levels,attach,DistanceQueue
def example():
    row,col=np.mgrid[0:33,0:21]
    u=col/20-.5; v=row/32
    x=np.stack([u*(.38+.27*v),.12+.18*v+.02*u*u,1.48-v*.86],axis=-1)
    pin=np.ones((33,21),'f');pin[0]=0.
    return x,pin
def bake(path,src=None,material='普通棉布'):
    if src:
        with np.load(src,allow_pickle=False)as file:
            x=file['control'];pin=file['pin']
    else:x,pin=example()
    if x.ndim!=3 or x.shape[2]!=3 or min(x.shape[:2])<5 or pin.shape!=x.shape[:2]:
        raise ValueError('Expected control: H x W x 3 and pin: H x W, dimensions >= 5.')
    if not np.isfinite(x).all() or not np.isfinite(pin).all() or pin.min()<0 or pin.max()>1:
        raise ValueError('Invalid control or pin values')
    h,w,_=x.shape
    profile,mesh,_=compile_panel(dict(control=x,pin=pin),material,path,name='Panel',reach=.34)
    mapping=dict(asset=np.frombuffer(sha256(profile.read_bytes()+mesh.read_bytes()).digest(),'u1'))
    # Only for a uniform rectangular open sheet. Keep the last row and column.
    for level,stride in [(1,2),(2,4)]:
        a=np.unique(np.r_[np.arange(0,h,stride),h-1])
        b=np.unique(np.r_[np.arange(0,w,stride),w-1])
        mapping['u0_'+str(level)]=(a[:,None]*w+b).astype('i').ravel()
        mapping['t0_'+str(level)]=codec.triangles(len(a),len(b))
    archive=path/'Panel.lod.npz';np.savez(archive,**mapping)
    return profile,mesh,archive
def run(path,src=None,material='普通棉布'):
    profile,mesh,archive=bake(path,src,material)
    model=codec.read_mesh(mesh)[0];levels=load_levels(profile,mesh,archive)
    rest=codec.read(profile)[0]['bind']
    centre=(rest.min(0)+rest.max(0))/2
    radius=float(np.linalg.norm(rest-centre,axis=1).max()+.6)
    with ExitStack()as stack:
        o=stack.enter_context(Outfit(profile,mesh,weather='worn'))
        views=attach(o,levels)
        api=o.actor.api
        full=np.ctypeslib.as_array((C.c_float*(3*model['n'])).from_address(api.fit_draw_read(o.draw,0,7))).reshape(-1,3)
        team=stack.enter_context(Crowd([o],lanes=1))
        q=DistanceQueue(1)
        log=[];seen=set();peak=0.
        for j in range(181):
            depth=14.5+11.5*math.cos(j*math.pi/90.)
            camera=View(centre-[0,depth,0],(0,1,0))
            q.advance(team,camera,[centre],radius,1.65,air=(.6,2.6,0))
            active=[]
            for level in range(3):
                if not q.mask[0]&(1<<level):continue
                seen.add(level);active.append(level)
                pos=views[0,level][0] if level else full
                ref=rest[levels[0,level]['source']] if level else rest
                if not np.isfinite(pos).all():raise ArithmeticError('non-finite surface')
                peak=max(peak,float(np.linalg.norm(pos-ref,axis=1).max()))
                if j in (0,60,90):
                    # Independent OBJ snapshots for checking mesh scale and winding.
                    tri=levels[0,level]['tri'] if level else model['tri']
                    with (path/f'step_{j}_level_{level}.obj').open('x',encoding='utf8')as out:
                        np.savetxt(out,pos,fmt='v %.7f %.7f %.7f')
                        np.savetxt(out,tri+1,fmt='f %d %d %d')
            log.append([j,depth,q.pixels[0],q.detail[0],q.mix[0],active])
        assert seen=={0,1,2} and o.actor.ticks==181
        assert log[90][3]==0 and log[90][5]==[0]
        q.full(team);team.step(air=(0.,1.,0.))
        assert np.isfinite(full).all()
        evidence=dict(material=material,frames=len(log),peak_travel_m=peak,levels=sorted(seen),
                      columns=['tick','metres','pixels','physics','display','active_mesh_levels'],trace=log)
        (path/'trace.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=1),'utf8')
        print(material,len(rest),'points, levels',sorted(seen),'peak',round(peak,5),'m')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('output',type=Path,help='New folder for this run')
    p.add_argument('--material',choices=names(),default='普通棉布')
    p.add_argument('--input',type=Path,help='NPZ with control and pin')
    a=p.parse_args();run(a.output,a.input,a.material)
