"""Independent Blender intersection pass. In-band solver reports do not replace this test."""
from pathlib import Path
import csv,sys,json
import numpy as np
from mathutils.bvhtree import BVHTree
pairs=[(0,1),(0,2),(0,3),(1,2),(1,3),(2,3)]
def verify(directory):
    d=Path(directory)
    with np.load(d/'motion.npz')as archive:
        X=[archive['x'+str(i)]for i in range(4)]
        F=[archive['f'+str(i)].astype(int)for i in range(4)]
        free=[None]+[archive['free'+str(i)]for i in [1,2,3]]
    faces=[i.tolist()for i in F]
    def tree(i,x):return BVHTree.FromPolygons(x.tolist(),faces[i],all_triangles=True,epsilon=0.)
    assert all(np.isfinite(x).all()for x in X)
    results=[];same=[];highlights=[]
    for k in range(len(X[0])):
        form=tree(0,X[0][k])
        tick=[]
        for stage in range(3):
            b=[form]+[tree(i,X[i][k,stage])for i in [1,2,3]]
            contacts=[b[i].overlap(b[j])for i,j in pairs]
            tick.append([len(x)for x in contacts])
            for p,hits in enumerate(contacts):
                if not hits:continue
                i,j=pairs[p]
                for a,c in hits:highlights.append([k,stage,i,j,a,c])
            if stage==2:
                own=[]
                for i in [1,2,3]:
                    u=b[i].overlap(b[i])
                    own.append(sum(1 for a,c in u if a<c and set(faces[i][a]).isdisjoint(faces[i][c])))
                same.append(own)
        results.append(tick)
    g=np.array(results)
    np.save(d/'hits.npy',np.asarray(highlights,np.int32).reshape(-1,6))
    with (d/'intersections.csv').open('x',encoding='utf8',newline='')as f:
        w=csv.writer(f)
        w.writerow(['frame','stage']+[str(i)+'>'+str(j)for i,j in pairs])
        for t,steps in enumerate(results):
            for z,s in enumerate(steps):w.writerow([t,z,*s])
    with (d/'self.csv').open('x',encoding='utf8',newline='')as f:
        w=csv.writer(f);w.writerow(['frame','skirt','coat','mantle'])
        for t,row in enumerate(same):w.writerow([t,*row])
    m=g.sum(axis=2)
    meta=dict(frames=len(results),selfFrames=np.count_nonzero(same,axis=0).tolist(),badFrames=np.count_nonzero(m,axis=0).tolist(),byPair=np.count_nonzero(g,axis=0).tolist(),
         worstFrame=m.argmax(axis=0).tolist(),worstCount=m.max(axis=0).tolist(),parts={})
    print('Pairs',pairs,'steps with hits',meta['badFrames'],'by pair',meta['byPair'],'peak',meta['worstCount'],'frame',meta['worstFrame'])
    print('Nonadjacent intersections on final panels',meta['selfFrames'])
    for i in [1,2,3]:
        x=X[i];f=F[i]
        a,b=np.unique(np.sort(np.c_[f.reshape(-1),np.roll(f,1,axis=1).reshape(-1)],axis=1),axis=0).T
        lengths=np.linalg.norm(x[:,:,a]-x[:,:,b],axis=-1)
        ratio=lengths/lengths[0,0]
        pins=np.max(np.linalg.norm(x[:,2,free[i]==0]-x[:,0,free[i]==0],axis=-1))
        meta['parts'][str(i)]=dict(peakStretch=ratio.max(axis=(0,2)).tolist(),p99=np.percentile(ratio,99,axis=(0,2)).tolist(),
                    maxPushM=float(np.linalg.norm(x[:,2]-x[:,1],axis=-1).max()),pinError=float(pins))
        print('surface',i,meta['parts'][str(i)])
    (d/'geometry.json').write_text(json.dumps(meta,indent=2),'utf8')
    return meta

if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:]
    report=verify(args[0])
    if '--inspect'not in args:
        assert report['frames']==300 and report['badFrames'][1]>0
        assert report['badFrames'][2]==0 and not any(report['selfFrames'])
        for part in report['parts'].values():
            assert part['pinError']<.00001 and part['peakStretch'][2]<1.10
        print('PASS independent garment group')
