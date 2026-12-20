"""Compare like-for-like full and reduced runs in physical metres."""
from pathlib import Path
import numpy as np
import json,sys

def compare(base,candidate,inspect=False):
    cfg=[json.loads((d/'case.json').read_text('utf-8')) for d in (base,candidate)]
    if any(cfg[0][k]!=cfg[1][k] for k in ['coupled','variant','accelerated','frames','layout']):
        raise ValueError('Expected same material, cut, solver, motion and output topology')
    if cfg[0]['reduced'] or not cfg[1]['reduced'] or not cfg[0]['coupled']:
        raise ValueError('Use a full live run first and a reduced live run second')
    report={'counts':[a['controls']for a in cfg],'parts':{},'steps':cfg[0]['frames']}
    print('Controls',report['counts'])
    with np.load(base/'motion.npz')as a,np.load(candidate/'motion.npz')as b:
        for key in ['pose','x0','caps','f0','f1','f2','f3','uv1','uv2','uv3','free1','free2','free3']:
            if not np.array_equal(a[key],b[key]):raise ValueError('Changed '+key)
        for k in ('1','2','3'):
            x=a['x'+k];y=b['x'+k]
            if not np.array_equal(x[:,0],y[:,0]):raise ValueError('Changed skin pose '+k)
            u=a['free'+k]>0
            err=np.linalg.norm(x[:,2]-y[:,2],axis=-1)
            if not np.isfinite(err).all():raise ValueError('Nonfinite positions')
            f,i=np.unravel_index(err.argmax(),err.shape)
            metrics=np.percentile(err[:,u],[50,95,99,100])
            report['parts'][k]=dict(p50_p95_p99_max_m=metrics.tolist(),frame=int(f),vertex=int(i))
            print('Free surface',k,'mm p50 p95 p99 max',np.round(metrics*1000,4),'peak at',f,i)
    ok=all(p['p50_p95_p99_max_m'][1]<.003 and p['p50_p95_p99_max_m'][3]<.025
           for p in report['parts'].values())
    report['withinSampleBudget']=ok
    (candidate/'difference.json').write_text(json.dumps(report,indent=2),'utf8')
    if not ok and not inspect:raise AssertionError('Shape change beyond the sample limits')
    print('Within sample displacement budget',ok,'check both collision reports separately')
if __name__=='__main__':compare(*map(Path,sys.argv[1:3]),inspect='--inspect'in sys.argv)
