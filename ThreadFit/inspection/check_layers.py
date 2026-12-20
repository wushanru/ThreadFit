"""Blender CLI. Check every simulated frame with an independent BVH."""
from pathlib import Path
from mathutils.bvhtree import BVHTree
import numpy as np
import sys,csv,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contact import Audit
pairs=[(0,1),(1,2),(0,2),(0,3),(1,3),(2,3)]
def test(directory):
    path=Path(directory)
    archive=np.load(path/'trace.npz')
    x=[archive['x'+str(i)]for i in range(4)];t=[archive['f'+str(i)].tolist()for i in range(4)]
    outputs=[]
    for k in range(len(x[0])):
        sphere=BVHTree.FromPolygons(x[3][k].tolist(),t[3],all_triangles=True,epsilon=0.)
        sample=[]
        for stage in range(3):
            b=[BVHTree.FromPolygons(x[i][k,stage].tolist(),t[i],all_triangles=True,epsilon=0.)for i in range(3)]+[sphere]
            sample.append([len(b[i].overlap(b[j])) for i,j in pairs])
        outputs.append(sample)
    a=np.array(outputs)
    print('Pairs',pairs,'nonzero frames per pair',np.count_nonzero(a,axis=0),'max',a.max(0),flush=True)
    print('frame with any',np.count_nonzero(a.sum(2),axis=0),'worst',np.argmax(a.sum(2),axis=0))
    with open(path/'overlap.csv','w',newline='')as f:
        w=csv.writer(f)
        w.writerow(['frame','stage']+[str(i)+'-'+str(j)for i,j in pairs])
        for k in range(len(x[0])):
            for stage in range(3):w.writerow([k,stage,*outputs[k][stage]])
    z=np.array([np.linalg.norm(p[:,2]-p[:,1],axis=-1).max()for p in x[:3]])*1000
    print('Max display correction mm',z)
    for i in [0,1,2]:
        e=np.array(t[i]);p=x[i];lens=np.linalg.norm(p[:,:,e,:]-p[:,:,e[:,[2,0,1]],:],axis=-1)
        ratios=lens/lens[:1,:1]
        print(i,'peak ratios by stage',ratios.max(axis=(0,2,3)))
        if ratios[:,2].max()>1.18:raise AssertionError('unexpected stretch')
    if not a[:,0].any() or not a[:,1].any():raise AssertionError('missing positive sample')
    if a[:,2].any():raise AssertionError('intersection in final sample')
    return a,x,t
if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:]
    a,x,t=test(args[0])
    if len(args)>1:
        counts=(a.sum(2)>0).sum(0)
        note=f'同一阵风和移动球体，{len(a)} 帧中检出相交的帧数依次为 {counts[0]}、{counts[1]}、{counts[2]}。60 Hz 求解，四分之一速回放。'
        view=Audit('三层布 · 接触复查',['独立布层','层间支撑','最终检查'],note)
        start=int(np.argmax(a[:,1,:,].sum(1)))
        view.sequence=dict(initial=start,rate=15)
        for k in range(len(a)):
            m=[]
            for j in range(4):
                p=x[j][k][...,[0,2,1]].copy()
                p[...,2]*=-1
                m.append(dict(name=['内层','中层','外层','球体'][j],color=['#e2b45a','#377d77','#a6556a','#7c8483'][j],
                              xyz=p,tri=np.asarray(t[j])))
            label='第 %03d 帧 · %.3f s'%(k+1,k/60)
            view.record(label,label,m,pairs,int(a[start,1].argmax()),[-.82,.18])
        view.write(args[1])
    print('PASS')
