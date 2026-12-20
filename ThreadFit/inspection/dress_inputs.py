"""Export ordinary skin poses, winds and capsule transforms. No simulated cloth."""
from pathlib import Path
import sys,argparse,json
import numpy as np
from dress import FRAMES,PIVOT,form,capsule_mesh,garment,skin,rx
from threadfit_wardrobe.live import vector,basis,world_sources,spin_from_basis

def export(target):
    case=json.loads((target/'case.json').read_text(encoding='utf8'))
    if not case['coupled'] or case['frames']!=FRAMES:raise ValueError('Expected a live fixed-step run')
    variant=case.get('variant',False)
    z=[garment(i,variant)for i in (1,2,3)]
    _,st=form(0,variant)
    body,f=capsule_mesh(st['capsules'])
    last=None
    with (target/'inputs.bin').open('xb')as stream:
        def ints(*x):stream.write(np.ascontiguousarray(x,'<i4').tobytes())
        def floats(x):stream.write(np.ascontiguousarray(x,'<f4').tobytes())
        ints(0x32534654,FRAMES,len(body),f.size,len(st['capsules']))
        ints(*f.ravel())
        for item in z:
            spec=item['spec']
            ints(len(item['rest']),32 if variant else 0)
            floats([spec.reach]);floats(spec.pin)
        for k in range(FRAMES):
            a,state=form(k,variant)
            R=basis(state['rotation'])
            floats(vector(state['root'])@R);floats(spin_from_basis(last,R,60));last=R
            floats(PIVOT);floats(world_sources(state['streams'],R));floats(state['capsules'])
            floats(capsule_mesh(state['capsules'])[0])
            for item in z:
                floats(skin(item['rest'],a,item['weight']))
                axis=item['outward']
                floats(axis+item['weight'][:,None]*(axis@rx(a).T-axis))
    print('Saved unbaked inputs',FRAMES)
def compare(target,p):
    with np.load(target/'motion.npz')as archive:
        expected=np.concatenate([archive['x'+str(i)][:,2]for i in (1,2,3)],axis=1)
    measured=np.fromfile(p,'<f4').reshape(expected.shape)
    d=np.linalg.norm(measured-expected,axis=2)
    print('Unity vs Python (m)',d.size,'positions, median p95 max',np.percentile(d,[50,95,100]))
    if not np.isfinite(d).all() or d.max()>.0001:raise AssertionError('display mismatch')
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('folder',type=Path)
    a.add_argument('--compare',type=Path)
    opt=a.parse_args()
    if opt.compare is not None:compare(opt.folder,opt.compare)
    else:export(opt.folder)
