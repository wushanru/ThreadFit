"""Source-only end-to-end smoke and regression tests. Run from a fresh checkout."""
from pathlib import Path
from contextlib import ExitStack
import json,sys,time,math,argparse
import numpy as np
import threadfit as tf
import scenes,portable_panel
from threadfit_wardrobe import Crowd,View
from threadfit_wardrobe.lod import DistanceQueue,load_levels,attach
from threadfit_materials import names

def require(ok, detail):
    if not ok:raise RuntimeError(detail)
def trial(files,fast=True,linear=.45,spin=.40,air=True,streams=True):
    with tf.Cloth(*files,accelerated=fast) as c:
        c.inertia(linear,spin);c.motion_air(air,air)
        frames=[]
        for i in range(420):
            a=scenes.courier_pose(i/60)
            if not streams:a['streams']=None
            frames.append(np.concatenate(c.step(**a)))
    return np.array(frames)
def crowd_test(root,count,steps):
    profile,mesh,archive=portable_panel.bake(root)
    levels=load_levels(profile,mesh,archive)
    report={}
    for hot in (False,True):
        with ExitStack()as stack:
            actors=[stack.enter_context(tf.Cloth(profile,mesh,accelerated=hot)) for _ in range(count)]
            maps=[attach(o,levels) for o in actors]
            team=stack.enter_context(Crowd(actors,lanes=min(8,count),priority_pool=hot))
            q=DistanceQueue(count)
            centres=np.array([((i%5-2)*1.13,float(2.5+i//5*3),1.) for i in range(count)])
            costs=[];near=[];masks=set()
            for i in range(steps+16):
                eye=[0,-5+5*math.sin((i-16)/(steps-1)*math.pi),1.1]
                view=View(eye,(0,1,0))
                t=time.perf_counter_ns()
                if hot:
                    q.advance(team,view,centres,1.28,1.74,air=(.65,2.5,0),priority=np.arange(count)==2)
                else:team.step(air=(.65,2.5,0))
                elapsed=(time.perf_counter_ns()-t)*1e-6
                near.append(actors[2].actor.x[0].copy())
                if i>=16:
                    costs.append(elapsed)
                    if hot:masks.update(map(int,q.mask))
            if hot:
                err=float(np.max(np.abs(np.array(near)-truth)))
                require(err<.00001,'priority panel drift')
                require(4 in masks and 1 in masks,'expected distant and near levels')
                report.update(near_max_component_m=err,display_masks=sorted(masks))
            else:truth=np.array(near)
            require(all(o.actor.ticks==steps+16 for o in actors),'missed tick')
            report['adaptive' if hot else 'full']=dict(p50_ms=float(np.median(costs)),p95_ms=float(np.percentile(costs,95)),max_ms=max(costs))
    return report

def check(root,bench=False):
    root=Path(root)
    root.mkdir(parents=True,exist_ok=False)
    files=tf.compile_outfit(root/'paired',scenes.cape())
    master=trial(files)
    def dist(alt,start=0,stop=420):return float(np.linalg.norm(master[start:stop]-alt[start:stop],axis=2).max()*1000)
    report=dict(material_count=len(names()),stop_delta_mm=dist(trial(files,linear=0),127,170),
        spin_delta_mm=dist(trial(files,spin=0),182,240),
        relative_air_mm=dist(trial(files,air=False),70,120),
        stream_delta_mm=dist(trial(files,streams=False),270,415),
        acceleration_build_delta_mm=dist(trial(files,fast=False)))
    for name in ['stop_delta_mm','spin_delta_mm','relative_air_mm','stream_delta_mm']:
        require(report[name]>.05,name)
    require(report['acceleration_build_delta_mm']<.01,'near quality changed')
    # A zero-relative-wind test. Equal constant ambient and root velocities
    # must cancel, including the initial step without previous history.
    with tf.Cloth(*files) as a,tf.Cloth(*files) as b:
        for _ in range(26):
            x=a.step(root=[1,-2,0],air=[1,-2,0]);y=b.step()
        report['comoving_error_m']=max(float(abs(u-v).max()) for u,v in zip(x,y))
        require(report['comoving_error_m']<.00001,'motion air was applied twice')
        a.discontinuity();a.reset()
    with tf.Cloth(*files) as c:
        c.reference_mode()
        layers=scenes.cape();pose={k:p.control.reshape(-1,3) for k,p in enumerate(layers)}
        c.reference_body(np.array([[0,0,1],[.1,0,.9]],'f'))
        for i in range(8):x=c.step(poses=pose)
        report['reference_calm_m']=max(float(abs(v-pose[k]).max()) for k,v in enumerate(x))
        require(report['reference_calm_m']<.0001,'reference moved in calm')
    # A new numeric input. No authored model files.
    v,pin=portable_panel.example()
    anchor=tf.Panel(v[::2,::2],pin[::2,::2],'gauze')
    bad=tf.Panel(anchor.control,np.full_like(anchor.pin,1.1))
    try:tf.compile_outfit(root/'bad',[bad])
    except ValueError:pass
    else:raise RuntimeError('Invalid pin accepted')
    results=[]
    for mat in names():
        anchor.material=mat
        f=tf.compile_outfit(root/'materials',[anchor],stem='case'+str(len(results)))
        with tf.Cloth(*f) as cloth:
            for i in range(55):surf=cloth.step(air=(.6,1.9,0))[0]
            require(np.isfinite(surf).all(),'material')
            results.append(float(np.linalg.norm(surf[-1]-anchor.control[-1,-1])))
    report['material_corner_m']=dict(zip(names(),results))
    require(np.ptp(results)>.001,'materials have no effect')
    for case in ['courier','bed']:
        data=scenes.simulate(root,case)
        require(data['pin_drift_mm']<.2 and data['max_axial_extension_pct']<8,case+' anchor/stretch check')
        if case=='bed':
            before,lift,after=data['raised_patch_z_m']
            require(lift-before>.12 and abs(after-before)<.05 and data['bed_depth_mm']<2,'bed contact/release')
        else:require(data['linked_min_y_mm']>=5.5 and data['sampled_body_depth_mm']<2,'paired layer or character contact')
        report[case]=data
    from inspection.test_reference import create
    from inspection.test_surfaces import verify as test_surface
    (root/'fitted').mkdir()
    create(root/'fitted')
    from inspection.inspect_fit import inspect,required
    for folder,filename,pairs in [('courier','Fabric.bytes',[(0,1)]),('fitted','example.bytes',[(0,1),(1,2)])]:
        info=inspect((root/folder/filename).read_bytes())
        require(not required(info,pairs),'missing asset links')
        (root/folder/'links.json').write_text(json.dumps(info,indent=2),'utf8')
        if folder=='fitted':
            require(len(required(info,[(0,2)]))==1,'missing direct parent not detected')
    test_surface()
    test_surface('Accelerated')
    from inspection.test_layers import test as test_group
    from inspection.check_round import test as test_round
    test_group();test_group('Accelerated');test_round()
    report['ordered_contacts']=['step','live_planes','edge','pin','reduced','round']
    report['surface_contact']=['edge','pin','refit','separated','reject_invalid']
    portable_panel.run(root/'lod',material='silk')
    if bench:report['cpu_50_panels_120_ticks']=crowd_test(root/'crowd',50,120)
    (root/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),'utf8')
    print('PASS',root/'report.json')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output');parser.add_argument('--bench',action='store_true')
    a=parser.parse_args();check(a.output,a.bench)
