"""Three separately loaded, curved garments on a jointed tailor's form.
Python orchestrates the existing native runtime. Only the body and gusts
have key poses. No input cloth trajectories, user assets, network or GPU.
"""
from pathlib import Path
from contextlib import ExitStack
from time import perf_counter_ns as now
import sys,json,math,csv,argparse
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from threadfit import Panel,Cloth,compile_outfit
from threadfit_materials import codec
from runtime.layers import Layers

UP=np.array([0.,0.,1.])
PIVOT=np.array([0.,0.,1.02])
PAIRS=[(0,1),(0,2),(0,3),(1,2),(1,3),(2,3)]
NAMES=['Form','Skirt','Open coat','Mantle']
FRAMES=300

def smooth(x):
    y=np.clip(x,0.,1.)
    return y*y*(3.-2.*y)

def keys(t,*samples):
    for (a,p),(b,q) in zip(samples,samples[1:]):
        if t<=b:return p+(q-p)*float(smooth((t-a)/(b-a)))
    return samples[-1][1]

def rx(a):
    c,s=np.cos(a),np.sin(a)
    return np.array([[1.,0.,0.],[0.,c,-s],[0.,s,c]])

def skin(p,angle,weight):
    # Linear skinning of the two upper garment guides around the waist.
    return (p+weight[:,None]*((p-PIVOT)@rx(angle).T-(p-PIVOT))).astype('f')

def form(t,variant=False):
    # Fixed 60 Hz. Independent knee lift, forward bend, root turn and braking.
    a=keys(t,(0,0),(54,0),(88,-.47),(110,-.47),(144,0),(300,0))
    dy=keys(t,(0,0),(20,0),(52,.214),(64,.195),(96,.048),(144,-.13),(171,0),
            (194,.15),(220,-.136),(240,.09),(254,0),(300,0))
    yaw=keys(t,(0,0),(153,0),(199,1.27),(300,1.27))
    v=keys(t,(0,0),(130,0),(173,2.75),(212,2.75),(222,0),(300,0))
    g=keys(t,(0,0),(24,0),(55,2.8),(86,2.),(140,0),(177,-2.),(219,-4.),(241,5.2),(268,0),(300,0))
    if variant:
        # Reverse the lead leg and the turn. A second lunge occurs under
        # a transverse gust while the previous skirt swing is still in flight.
        dy=-1.06*dy
        yaw=-yaw*1.36
        a=1.08*a+keys(t,(0,0),(172,0),(207,-.34),(231,-.34),(255,0),(300,0))
        g=-1.25*g
    c,s=math.cos(yaw),math.sin(yaw)
    r=np.array([[c,-s,0.],[s,c,0.],[0.,0.,1.]])
    caps=[]
    def cap(p,q,radius):caps.append([*p,radius,*q,radius])
    cap(PIVOT,PIVOT+rx(a)@(UP*.25),.131)
    cap([0,0,.868],PIVOT,.123)
    for side in [-1,1]:
        y=side*dy
        hip=np.array([.079*side,0.,.883])
        knee=hip+np.array([0.,y,-math.sqrt(.405**2-y*y)])
        foot=knee+np.array([0.,-1.15*y,-math.sqrt(.396**2-(1.15*y)**2)])
        cap(hip,knee,.069)
        cap(knee,foot,.056)
        cap(foot,foot+np.array([0.,.116,-.012]),.053)
    return a,dict(rotation=r,root=r@[0.,v,0.],pivot=PIVOT,
       streams=np.array([[.9*g,-g,g*.13,0,0,0,1],[g*.45,g*.8,0,0,0,3,-3]],'f'),
       capsules=np.array(caps,'f'))

def capsule_mesh(caps,cols=14,rings=3):
    # Actual closed triangle surfaces used for verification. No hidden skin.
    theta=np.arange(cols)*math.tau/cols
    angles=np.arange(-rings+1,1)*(.5*math.pi/rings)
    angles=np.r_[angles,-angles[::-1]]
    n=len(angles)
    faces=codec.triangles(n,cols,True)
    line=np.arange(cols,dtype='i');other=np.roll(line,-1)
    f=np.r_[faces,np.c_[line,other,line*0+n*cols],
           np.c_[other+(n-1)*cols,line+(n-1)*cols,line*0+n*cols+1]]
    pos=[]
    for seg in caps:
        p,q=seg[:3],seg[4:7];radius=seg[3]
        z=q-p;z/=np.linalg.norm(z)
        y=np.cross(z,[1.,0.,0.]);y/=np.linalg.norm(y)
        x=np.cross(y,z)
        xy=x*np.cos(theta[:,None])+y*np.sin(theta[:,None])
        origin=np.repeat([p,q],rings,axis=0)
        section=origin[:,None,:]+radius*(np.cos(angles)[:,None,None]*xy+
                                        np.sin(angles)[:,None,None]*z)
        pos.append(np.vstack([section.reshape(-1,3),p-radius*z,q+radius*z]))
    return np.vstack(pos).astype('f'),np.vstack([f+i*len(pos[0])for i in range(len(pos))]).astype('i')

def garment(k,variant=False):
    h,w=([(20,36),(16,28),(18,23)] if variant else [(18,32),(19,33),(16,17)])[k-1]
    row,col=np.mgrid[:h,:w]
    v=row/(h-1);u=col/(w if k==1 else w-1)
    if k==1:
        theta=math.tau*u
        z=1.03-(.704 if variant else .655)*v
        radius=.165+(.19 if variant else .164)*v+.008*v*np.cos((10 if variant else 8)*theta)
        free=smooth(row/2.3);bend=v*0
    elif k==2:
        front=.215 if variant else .17
        theta=front+(math.tau-2*front)*u
        z=1.355-.62*v
        radius=.159+.031*smooth((z-1.06)/.22)+.114*np.maximum(0.,(1.095-z)/.36)
        free=smooth(row/2.)*(.12+.88*smooth((1.195-z)/.21))
        bend=smooth((z-.96)/.14)
    else:
        theta=math.pi+2.5*(u-.5)
        z=1.375-(.48 if variant else .55)*v
        radius=.186+.035*smooth((z-1.07)/.245)+.12*np.maximum(0.,(1.1-z)/.37)
        free=smooth(row/2.5);bend=smooth((z-.966)/.16)
    normal=np.stack([np.sin(theta),np.cos(theta),v*0],2)
    x=normal*radius[:,:,None]+z[:,:,None]*UP
    spec=Panel(x.astype('f'),free,material=(['linen','cotton','silk']if variant else ['cotton','linen','silk'])[k-1],
               reach=[.085,.08 if variant else .065,.094][k-1],closed=k==1,clearance=.008,
               exposure=[.54,.64,.68][k-1],extension=.044,bias_guard=variant)
    return dict(spec=spec,tri=codec.triangles(h,w,k==1),rest=x.reshape(-1,3),
                outward=normal.reshape(-1,3),weight=bend.ravel(),size=[h,w],uv=np.c_[u.ravel(),v.ravel()])

def trial(destination,frames=FRAMES,accelerated=True,save=True,coupled=True,variant=False,reduced=False,probe=False):
    reduced=reduced or probe
    target=Path(destination)
    target.mkdir(parents=True,exist_ok=False)
    specs=[garment(i,variant)for i in (1,2,3)]
    _,state=form(0,variant)
    body,bf=capsule_mesh(state['capsules'])
    data=dict(f0=bf)
    detail=[];timings=[];summary=[]
    with ExitStack() as stack:
        layers=stack.enter_context(Layers(4,'Accelerated'if accelerated else 'ThreadFit'))
        layers.panel(0,len(body),bf)
        actors=[];counts=[];maps=[]
        for i,z in enumerate(specs,1):
            s=z['spec']
            folder=target/'dense' if reduced else target
            files=compile_outfit(folder,[s],stem='part'+str(i))
            if reduced:
                from inspection.retarget import convert
                plan=([(16,28),(13,22),(13,17)] if variant else [(14,24),(15,25),(12,13)])[i-1]
                if not probe:
                    rows,cols=z['size']
                    plan=([r for r in range(rows)if r!=3],cols)if i==2 else (rows,cols)
                cooked=convert(files[0].read_bytes(),[[plan]])
                files=(target/files[0].name,target/files[1].name)
                files[0].write_bytes(cooked)
                files[1].write_bytes((folder/files[1].name).read_bytes())
            sim=stack.enter_context(Cloth(*files,accelerated=accelerated))
            sim.actor.capsule_limits(0,12,1.035,2.)
            if s.bias_guard:sim.surface_policy(0,32,s.pin.ravel())
            mapping=sim.control_map(0)
            counts.append(len(mapping[0]))
            maps.append(mapping)
            actors.append(sim)
            layers.panel(i,len(z['rest']),z['tri'],max_push=.042,movable=s.pin.ravel())
            data['f'+str(i)]=z['tri']
            data['uv'+str(i)]=z['uv'].astype('f')
            data['free'+str(i)]=s.pin.ravel().astype('f')
        for a,b in PAIRS[::-1]:
            layers.contact(a,b,gap=.0025 if a==0 else .0035,search=.055)
        for t in range(frames):
            angle,state=form(t,variant)
            base=[skin(z['rest'],angle,z['weight'])for z in specs]
            dirs=[(z['outward']+z['weight'][:,None]*(z['outward']@rx(angle).T-z['outward'])).astype('f')for z in specs]
            body,_=capsule_mesh(state['capsules'])
            start=now()
            layers.begin(t,passes=3,smooth=8,slope=.045)
            layers.put(0,t,body)
            raw=[];step_ns=0
            for i,(actor,p,axis,z) in enumerate(zip(actors,base,dirs,specs),1):
                if coupled:
                    drivers,rest,bind=maps[i-1]
                    # Retain exact values at direct-binding points. For a general
                    # mesh, a control need not rest at its display driver.
                    guide=p[drivers] if np.array_equal(rest,bind) else rest+(p[drivers]-bind)
                    pl=layers.planes(i,t,guide,axis[drivers],offset=actor.actor.d[0][drivers],
                                     reach=z['spec'].reach,padding=.009)
                tm=now()
                raw.append(actor.step(poses={0:p},planes={0:pl} if coupled else None,**state)[0])
                step_ns+=now()-tm
                layers.put(i,t,raw[-1],axis)
            info=layers.solve()
            result=[layers.read(i)for i in [1,2,3]]
            end=now()
            if save:
                data.setdefault('caps',[]).append(state['capsules'])
                data.setdefault('x0',[]).append(body)
                for i in [1,2,3]:
                    data.setdefault('x'+str(i),[]).append(np.stack([base[i-1],raw[i-1],result[i-1]]))
                data.setdefault('pose',[]).append([angle,*state['root'],*state['streams'][:,:3].ravel()])
            ms=[step_ns*1.e-6,(end-start-step_ns)*1.e-6,(end-start)*1.e-6]
            timings.append(ms)
            summary.append([t,*ms,info['moved'],info['maxPush'],info['unresolved'],info['remaining'],info['degenerate']])
            for name,rec in info['pairs'].items():detail.append([t,name,*rec.values()])
    for name,columns,rows in [('timing','tick step_ms layers_ms both_ms moved push_m unresolved remaining_m degenerate'.split(),summary),
                              ('links',['tick','pair',*rec.keys()],detail)]:
        with (target/(name+'.csv')).open('x',encoding='utf-8',newline='')as f:
            w=csv.writer(f);w.writerow(columns);w.writerows(rows)
    (target/'case.json').write_text(json.dumps(dict(coupled=coupled,variant=variant,frames=frames,accelerated=accelerated,
       labels=NAMES,reduced=reduced,controls=counts,probe=probe,layout=[i['size']for i in specs]),indent=2),'utf8')
    if save:np.savez(target/'motion.npz',**data)
    a=np.array(summary)
    print('Steps, active projection, residual steps, max correction and residual (mm)',len(a),
      np.count_nonzero(a[:,4]),np.count_nonzero(a[:,6]),np.max(a[:,[5,7]],axis=0)*1000)
    print('Step, group, sum ms. Mean, P50, P95, P99, max')
    print(np.round(np.r_[np.mean(timings,axis=0)[None],np.percentile(timings,[50,95,99,100],axis=0)],4))

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('directory');cli.add_argument('--basic',action='store_true')
    cli.add_argument('--finish-only',action='store_true',help='Negative control: no live layer half spaces')
    cli.add_argument('--timing-only',action='store_true')
    cli.add_argument('--variant',action='store_true',help='Different material assignments, cuts and motion')
    cli.add_argument('--reduced',action='store_true',help='Retain render topology and reduce controls')
    cli.add_argument('--probe-coarse',action='store_true',help='Negative control for excessive coarsening, inspect only')
    args=cli.parse_args()
    trial(args.directory,accelerated=not args.basic,save=not args.timing_only,coupled=not args.finish_only,variant=args.variant,reduced=args.reduced,probe=args.probe_coarse)
