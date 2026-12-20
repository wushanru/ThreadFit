"""Two original examples. Only scene inputs move here. All fabric vertices come from the solver."""
from pathlib import Path
import argparse,json,math,time
import numpy as np
from threadfit import Panel,Cloth,compile_outfit,save_obj
from threadfit_materials import codec

def smooth(t):
    u=np.clip(t,0.,1.)
    return u*u*(3-2*u)
def cape(material='linen',rows=33,cols=25):
    # Courier faces -Y. The back panel fans away from boots. A half mantle over it
    # has a common shoulder attachment and its own independent hem.
    i,j=np.mgrid[:rows,:cols];v=i/(rows-1);u=j/(cols-1)*2-1
    x=u*(.216+.193*v)
    y=.175+.157*v-.076*u**2+(.012+.017*v)*np.cos(4*np.pi*u)
    z=1.432-.928*v-.052*u*u+.021*np.cos(np.pi*u)*v
    main=np.stack((x,y,z),-1).astype('f')
    pin=smooth(i/2)
    nf=(rows+2)//3
    top=main[:nf].copy()
    top[:,:,1]+=.018+.015*v[:nf]
    planes=np.zeros((nf,cols,4),'f');planes[:,:,1]=1
    planes[:,:,3]=top[:,:,1]-main[:nf,:,1]-.006
    return [Panel(main,pin,material,reach=.43,exposure=.84,extension=.034),
            Panel(top,pin[:nf],'silk',planes=planes,parent=0,links=np.arange(nf*cols),reach=.22,extension=.04)]

def courier_pose(t):
    # Movement schedule in world coordinates. A short run, braking, then a right turn.
    speed=3.35*smooth((t-.48)/.52)*(1-smooth((t-2.12)/.06))
    yaw=1.63*smooth((t-3.03)/.43)
    c,s=math.cos(yaw),math.sin(yaw)
    rot=np.array([[c,-s,0],[s,c,0],[0,0,1]],dtype='f')
    # Gait controls only the two legs. No wave or target motion is added to fabric.
    stride=math.sin(2*math.pi*1.68*(t-.48))*.165*speed/3.35
    caps=[[0,0,.84,.157,0,0,1.32,.146]]
    for sign in (-1,1):
        caps.append([.105*sign,0,.90,.085,.12*sign,sign*stride,.45,.071])
        caps.append([.12*sign,sign*stride,.45,.070,.12*sign,-sign*stride,.117,.058])
    fields=np.array([[0.,0.,0.,0.,0.,0.,1.],[0.,0.,0.,0.,0.,0.,1.]],'f')
    gain=smooth((t-4.2)/.42)*(1-smooth((t-6.07)/.56))
    fields[0]=[2.7*gain,4.1*gain,.5*gain,0,0,0,1]
    fields[1]=[1.8*gain,-3.2*gain,.4*gain,0,0,3.1,-3.08]
    return dict(rotation=rot,root=rot@[0,-speed,0],capsules=caps,streams=fields,pivot=(0,0,.91))

def bedding(material='quilt',half_width=.77,half_length=1.02,height=.564,drop=.285,rows=45,cols=47):
    """Head is at positive Y. Input is a flat, unstretched sheet above a box mattress.
    Author tangent stop planes for its top, sides and foot. No mattress simulation.
    """
    if min(rows,cols)<9 or not (0<drop<height and min(half_width,half_length)>drop):raise ValueError('Check bed dimensions in metres')
    i,j=np.mgrid[:rows,:cols]
    x=(2*j/(cols-1)-1)*(half_width+drop)
    y=.65*half_length-(1.65*half_length+drop)*i/(rows-1)
    z=np.full_like(x,height+.026)
    pin=np.ones_like(x)
    pin[(i==0)&(abs(x)<.62*half_width)]=0
    planes=np.zeros((*x.shape,4),'f')
    sx=abs(x)-half_width;sy=-y-half_length
    top=np.maximum(sx,sy)<.004
    side=(~top)&(sx>=sy);foot=(~top)&~side
    planes[top,2]=1;planes[top,3]=.016
    planes[side,0]=np.sign(x[side]);planes[side,3]=np.maximum(.0,sx[side]-.004)
    planes[foot,1]=-1;planes[foot,3]=np.maximum(.0,sy[foot]-.004)
    return [Panel(np.stack((x,y,z),-1),pin,material,planes=planes,reach=max(.63,drop+.3),preload=0,restore=.065,extension=.048)]

def bed_hand(t,half_width=.77,half_length=1.02,height=.564):
    # Smooth contact from below the free right edge. Hand exits outwards before return.
    lift=smooth((t-1.45)/1.25)
    x=half_width+.12-.077*lift+.43*smooth((t-3.1)/1.15)
    z=height-.43+.647*lift-.67*smooth((t-4.15)/.8)
    return dict(capsules=[[x,-.72*half_length,z,.066,x,-.44*half_length,z,.066]])

def metrics(X,panels):
    maxext=0;pinerr=0
    for j,p in enumerate(panels):
        base=p.control.reshape(-1,3);free=p.pin.ravel()>0
        pinerr=max(pinerr,float(np.linalg.norm(X[j][:,~free]-base[~free],axis=2).max(initial=0)))
        size=p.control.shape
        for axis in (1,2):
            rest=np.linalg.norm(np.diff(p.control,axis=axis-1),axis=2)
            live=np.linalg.norm(np.diff(X[j].reshape((-1,)+size),axis=axis),axis=3)
            maxext=max(maxext,float((live/rest-1).max()))
    return dict(pin_drift_mm=pinerr*1000,max_axial_extension_pct=100*maxext)
def simulate(root,case,material=None):
    folder=Path(root)/case
    garment=case=='courier'
    panels=cape(material or 'linen') if garment else bedding(material or 'quilt')
    files=compile_outfit(folder,panels)
    frames=432
    with Cloth(*files) as outfit:
        if not garment:outfit.force((0,0,-9.81))
        arrays=[np.empty((frames,p.control.shape[0]*p.control.shape[1],3),'f') for p in panels]
        duration=[]
        for i in range(frames):
            kw=(courier_pose if garment else bed_hand)(i/60)
            start=time.perf_counter_ns()
            xs=outfit.step(**kw)
            duration.append((time.perf_counter_ns()-start)*.000001)
            for array,x in zip(arrays,xs):array[i]=x
    if not all(np.isfinite(a).all() for a in arrays):raise ArithmeticError('invalid vertex')
    stats=metrics(arrays,panels)
    stats.update(frames=frames,points=sum(x.shape[1] for x in arrays),materials=[p.material for p in panels],
                 cpu_ms_p50_p95=np.percentile(duration[12:],[50,95]).tolist())
    if garment:
        gap=arrays[1][:,:,1]-arrays[0][:,:arrays[1].shape[1],1]
        stats.update(linked_min_y_mm=float(gap.min()*1000),hem_y_m=[float(arrays[0][i,-13,1]) for i in (0,123,137,208,340,431)])
        # Discrete vertices against the very same live leg and trunk capsules, independently of event counters.
        depth=0
        for i in range(frames):
            for cap in courier_pose(i/60)['capsules']:
                a=np.array(cap[:3]);ab=np.array(cap[4:7])-a
                v=arrays[0][i]-a;s=np.clip(v@ab/(ab@ab),0,1)
                depth=max(depth,float(np.max(cap[3]+(cap[7]-cap[3])*s-np.linalg.norm(v-s[:,None]*ab,axis=1))))
        stats['sampled_body_depth_mm']=1000*depth
    else:
        x,y,z=np.moveaxis(arrays[0],2,0)
        inside=(np.abs(x)<.77)&(np.abs(y)<1.02)
        stats.update(bed_depth_mm=float(max(0,(.564-z[inside]).max())*1000),
                     edge_drop_cm=float((.564-np.median(z[-1].reshape(panels[0].pin.shape)[8:-8,-1]))*100))
        moving=(arrays[0][0,:,0]>.755)&(arrays[0][0,:,1]<-.35)&(arrays[0][0,:,1]>-.85)
        stats['raised_patch_z_m']=[float(np.mean(z[i,moving])) for i in (78,179,431)]
    for j,p in enumerate(panels):
        tri=codec.triangles(*p.pin.shape)
        save_obj(folder/('layer%d.obj'%j),arrays[j][125 if garment else 179],tri)
    np.savez_compressed(folder/'playback.npz',**{'x%d'%j:v for j,v in enumerate(arrays)})
    (folder/'metrics.json').write_text(json.dumps(stats,indent=2),'utf8')
    print(case,stats,flush=True)
    return stats

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    parser.add_argument('--case',choices=['courier','bed','both'],default='both')
    parser.add_argument('--material',help='Optional single material id')
    args=parser.parse_args()
    for key in (['courier','bed'] if args.case=='both' else [args.case]):simulate(args.output,key,args.material)
