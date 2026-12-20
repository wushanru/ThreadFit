"""Rebuild an independent, inspectable ordered-contact comparison from source.
Run build.py first. No network, fixture downloads or recorded cloth required.
Use an empty new destination. The checker retains unsuccessful runs.
"""
from pathlib import Path
import argparse,json,subprocess,sys,shutil,os
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
def check(out,blender,extended=False):
    out=out.resolve()
    app=shutil.which(str(blender))
    if app is None:raise FileNotFoundError('Supply --blender path to the local Blender executable')
    if not (ROOT/'runtime/src/Accelerated.dll').is_file():
        raise FileNotFoundError('Run build.py in this source tree first')
    out.mkdir(parents=True,exist_ok=False)
    def run(*args):
        argv=list(map(str,args))
        print('>',subprocess.list2cmdline(argv),flush=True)
        subprocess.run(argv,cwd=ROOT,check=True)
    def py(script,*args):
        run(sys.executable,'-B','-X','utf8','inspection/'+script+'.py',*args)
    def motion(tag,args,inspect=False):
        target=out/tag
        opt=['--inspect'] if inspect else []
        py('dress',target,*args)
        run(app,'-b','--factory-startup','-t','4','--python-exit-code','1','-P',
            'inspection/check_dress.py','--',target,*opt)
        py('check_round',target,*opt)
        geo=json.loads((target/'geometry.json').read_text('utf-8'))
        perf=np.loadtxt(target/'timing.csv',delimiter=',',skiprows=1)
        if perf.shape!=(300,9) or not np.isfinite(perf).all():raise AssertionError('Incomplete timing data')
        if not inspect:
            if (perf[:,6:]!=0).any()or not (perf[:,4]>0).any():
                raise AssertionError('Inspect pair reports for unresolved contacts or missing coverage')
            py('dress_inputs',target)
        return target,geo
    summary={}
    for k in (['standard','variant']if extended else ['standard']):
        opts=[] if k=='standard' else ['--variant']
        bad,a=motion(k+'-separate',opts+['--finish-only'],True)
        good,b=motion(k,opts)
        if a['badFrames'][1]<=0 or a['badFrames'][2]<=0 or b['badFrames'][2]:
            raise AssertionError('Expected real negative and positive coverage')
        py('dress_view',bad,good,out/(k+'.html'))
        summary[k]=a['badFrames']+b['badFrames'][1:]
        if extended:
            low,_=motion(k+'-fewer',opts+['--reduced'])
            py('compare_dress',good,low)
    if extended:
        coarse,c=motion('deliberately-coarse',['--probe-coarse'],True)
        py('compare_dress',out/'standard',coarse,'--inspect')
        d=json.loads((coarse/'difference.json').read_text('utf-8'))
        if d['withinSampleBudget']:raise AssertionError('Review the expected loss of shape in the coarse probe')
    (out/'contact-summary.json').write_text(json.dumps(summary,indent=2),'utf8')
    print('PASS ordered contact. See the negative runs and displacement report too.',summary)

if __name__=='__main__':
    if not __debug__ or os.environ.get('PYTHONOPTIMIZE'):
        raise RuntimeError('Run with Python assertions enabled')
    a=argparse.ArgumentParser()
    a.add_argument('output',type=Path)
    a.add_argument('--blender',default='blender')
    a.add_argument('--full',action='store_true')
    args=a.parse_args()
    check(args.output,args.blender,args.full)
