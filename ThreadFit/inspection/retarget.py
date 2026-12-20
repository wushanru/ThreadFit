"""Build independent, smaller control lattices while retaining every visual vertex.
DRF3 regular material patches only. Reject unknown topology or unsupported contacts.
The output has the original runtime format. No frames or renderer are required."""
import sys,struct
from pathlib import Path
from dataclasses import dataclass
import numpy as np
def need(ok,reason):
    if not ok:raise ValueError(reason)
def read_parts(data):
    hd=struct.unpack_from("<4i",data)
    need(hd[:2]==(0x33465244,3) and hd[3]==len(data) and 1<=hd[2]<=16,"expected DRF3")
    pos=16
    def take(t,n,l=1):
        nonlocal pos
        need(n>=0 and l>0,"negative size")
        a=np.frombuffer(data,dtype="<"+t,count=n*l,offset=pos).reshape(n,l)
        pos+=a.nbytes
        return a.copy()
    parts=[]
    for layer in range(hd[2]):
        start=pos
        header=take("i4",16).ravel()
        n,ne,m,extras,contacts,vents,slits,smooths,inner,passes,flags=map(int,header[:11])
        need(1<=n<=160000 and 1<=m<=500000 and 0<=ne<=n*10 and not(flags&~255),"invalid part header")
        s=dict(header=header)
        for key,t,count,width in [
          ("rest","f4",n,3),("prop","f4",n,12),("edges","i4",ne,3),
          ("rim","i4",n,4),("planes","f4",n,4),("driver","i4",n,1),("sup","i4",n,2),
          ("bind","f4",m+extras,3),("skin","i4",m,8),("extra","i4",extras,8),
          ("walls","i4",contacts,6),("ports","i4",vents,8),("zones","i4",smooths,4)]:
            s[key]=take(t,count,width)
        other=pos
        for _ in range(slits):
            a,b=map(int,take("i4",5).ravel()[:2]);pos+=12*a*b+8*a
        if flags&1:pos+=4*m
        if flags&2:
            bh=take("i4",9).ravel();pos+=12*int(bh[1])*int(bh[2])*int(bh[3])
        if flags&4:
            pos+=32
            if flags&8:
                nv=int(take("i4",2)[1,0]);pos+=8*nv
        if flags&16:
            nv=int(take("i4",1)[0,0]);pos+=16*nv
        if flags&32:
            nc=int(take("i4",1)[0,0])
            for _ in range(nc):
                a,b=map(int,take("i4",3).ravel()[:2]);pos+=4*a*b
        if flags&64:pos+=16
        if flags&128:
            nc=int(take("i4",4)[0,0]);pos+=8*nc
        need(other<=pos<=len(data),"truncated extension")
        s["extension"]=data[other:pos]
        parts.append(s)
    need(pos==len(data),"unexpected trailing data")
    return parts
def encode(parts):
    data=b"".join(v if isinstance(v,bytes) else v.tobytes() for part in parts for v in part.values())
    return struct.pack("<4i",0x33465244,3,len(parts),len(data)+16)+data
def rim(c,r,loop):
    idx=np.arange(c*r)
    p=idx%c
    return np.c_[idx-p+((p-1)%c if loop else np.maximum(p-1,0)),
                 idx-p+((p+1)%c if loop else np.minimum(p+1,c-1)),
                 np.where(idx>=c,idx-c,idx),np.where(idx<(r-1)*c,idx+c,idx)].astype("<i4")
def coords(m,n,loop=False):
    if isinstance(n,(tuple,list)):
        need(len(n)<=m and all(type(v) is int for v in n),"explicit integer coordinates required")
        x=np.asarray(n,dtype=int)
    else:
        need(type(n) is int and 3<=n<=m,"dimensions must be 3..source size")
        x=np.rint(np.linspace(0,m if loop else m-1,int(n),endpoint=not loop)).astype(int)
    need(x.size>=3 and x[0]==0 and np.min(np.diff(x))>=1 and (x[-1]<m if loop else x[-1]==m-1),"keep borders / require increasing samples")
    return x
def edges(c,r,loop):
    y,x=np.mgrid[:r,:c];index=y*c+x
    for dr,dc in ((1,0),(0,1),(1,1),(1,-1),(2,0),(0,2)):
        keep=(y+dr<r)&(loop|((x+dc<c)&(x+dc>=0)))
        yield index[keep],((y+dr)*c+(x+dc)%c)[keep]
@dataclass
class Lattice:
    start:int
    stop:int
    target:int
    row:np.ndarray
    col:np.ndarray
    width:int
    wrap:bool
    def assign(self,old,new,region):
        # Map each old material coordinate to its enclosing retained cell.
        # Resolve U wrapping only for a declared ring. Never use 3D nearest neighbors.
        w=old[region,4:].view("<f4").astype('d')
        wt=np.sum(w,axis=1)
        idx=old[region,:4]-self.start
        ix=np.where(w>0,idx%self.width,0);iy=np.where(w>0,idx//self.width,0)
        if self.wrap:
            cross=np.any((ix==self.width-1)&(w>0),1)&np.any((ix==0)&(w>0),1)
            ix=np.where(cross[:,None]&(ix==0),self.width,ix)
        need(not np.any((np.ptp(np.where(w>0,ix,ix[np.arange(len(ix)),w.argmax(1),None]),axis=1)>1)|
                        (np.ptp(np.where(w>0,iy,iy[np.arange(len(iy)),w.argmax(1),None]),axis=1)>1)),
             "nonlocal display binding cannot be coarsened as a regular cell")
        width=len(self.col)
        tx=(ix*w).sum(1)/wt;ty=(iy*w).sum(1)/wt
        c=np.r_[self.col,self.width] if self.wrap else self.col
        i=np.clip(np.searchsorted(c,tx,side="right")-1,0,len(c)-2)
        j=np.clip(np.searchsorted(self.row,ty,side="right")-1,0,len(self.row)-2)
        u=np.clip((tx-c[i])/(c[i+1]-c[i]),0,1)
        v=np.clip((ty-self.row[j])/(self.row[j+1]-self.row[j]),0,1)
        a=self.target+j*width
        new[region,:4]=np.c_[a+i,a+(i+1)%width,a+width+i,a+width+(i+1)%width]
        new.view("<f4")[region,4:]=(np.c_[(1-u)*(1-v),u*(1-v),v*(1-u),u*v]*wt[:,None]).astype("<f4")
def reduce_panel(src,shapes,strain_power=2.,smooth_power=1.5,gravity_power=1.,build_report=None):
    zone=src["zones"].copy()
    implicit=len(zone)==0
    if implicit:
        zone=np.array([[0,int(src["header"][0]),0,0]],dtype="<i4")
    need(isinstance(shapes,(list,tuple)) and len(zone)==len(shapes),"one plan per material lattice")
    need(all(np.isfinite(t) and 0<=t<=6 for t in (strain_power,smooth_power,gravity_power)),"invalid scaling exponent")
    need(not(src["header"][10]&64),"a uniform self contact sheet requires new contact radii")
    old=src["edges"];lo=0;sel=[];spr=[];neigh=[];maps=[];tgt=0
    total=int(src["header"][0]);inside=np.zeros(len(old),bool);forward=np.full(total,-1,int)
    oldZone=np.full(total,-1,int);toNear=np.full(total,-1,int)
    for k,(start,stop,*_) in enumerate(zone.copy()):
        start=int(start);stop=int(stop)
        need(start==lo and start<stop<=total,"patches must partition control space")
        lo=stop;c=int(src["rim"][start,3])-start
        loop=src["rim"][start,0]==start+c-1;r=(stop-start)//max(c,1)
        need(c>=3 and r>=3 and c*r==stop-start and np.array_equal(src["rim"][start:stop],rim(c,r,loop)+start),"non-grid patch")
        spec=shapes[k] if shapes[k] is not None else (r,c)
        need(isinstance(spec,(tuple,list)) and len(spec)==2,"expected [rows,columns]")
        row,col=coords(r,spec[0]),coords(c,spec[1],loop)
        nr,nc=len(row),len(col);c0=tgt;tgt+=nr*nc
        z=Lattice(start,stop,c0,row,col,c,loop);maps.append(z)
        ix=(start+row[:,None]*c+col).ravel()
        sel.extend(ix.tolist());forward[ix]=np.arange(c0,tgt);oldZone[start:stop]=k
        dist=abs(np.arange(c)[:,None]-col[None,:]);dist=np.minimum(dist,c-dist) if loop else dist
        toNear[start:stop]=(c0+np.abs(np.arange(r)[:,None]-row[None,:]).argmin(1)[:,None]*nc+dist.argmin(1)).ravel()
        neigh.append(rim(nc,nr,loop)+c0);zone[k,:2]=c0,tgt
        fy,fx=(r-1)/(nr-1),(c-int(not loop))/(nc-int(not loop))
        zone.view("<f4")[k,2:]/=np.array([fy,fx])**smooth_power
        mask=((old[:,:2]>=start)&(old[:,:2]<stop)).all(1);inside|=mask
        local=old[mask]
        if nr==r and nc==c:
            local[:,:2]+=c0-start;spr.append(local);continue
        j=0
        for (a,b),(A,B) in zip(edges(c,r,loop),edges(nc,nr,loop)):
            block=local[j:j+len(a)];j+=len(a)
            need(np.array_equal(block[:,:2],np.c_[a,b]+start),"unsupported spring sequence")
            need(np.all(block[:,2]==block[0,2]),"variable material over a coarsened cell")
            e=np.zeros((len(A),3),dtype="<i4");e[:,:2]=np.c_[A,B]+c0
            dr,dc=A//nc-B//nc,abs(A%nc-B%nc)
            dc=np.minimum(dc,nc-dc) if loop else dc
            x=abs(col[A%nc]-col[B%nc]);x=np.minimum(x,c-x) if loop else x
            y=abs(row[A//nc]-row[B//nc])
            mult=((x*x+y*y)/(dr*dr+dc*dc))**(strain_power*.5)
            e.view("<f4")[:,2]=block.view("<f4")[0,2]*mult;spr.append(e)
        need(j==len(local),"extra material springs")
    need(lo==total,"missing controls")
    if tgt==total:
        if build_report is not None:build_report.append((total,tgt,sel))
        return src
    # A seam is a link with endpoints on separate cloth panels. Refuse a
    # one-sided reduction when seam sample rows fail to correspond.
    seams=old[~inside].copy()
    if len(seams):
        keep=forward[seams[:,:2]]>=0
        need((keep[:,0]==keep[:,1]).all(),"partially retained seam")
        seams=seams[keep[:,0]].copy();seams[:,:2]=forward[seams[:,:2]];spr.append(seams)
    skin=src["skin"];now=skin.copy();w=skin[:,4:].view("<f4")
    weights=w.sum(1)>0
    need((skin[:,:4]>=0).all() and (skin[:,:4]<total).all(),"invalid binding index")
    need(np.isfinite(w).all() and np.all(w>=0),"expected non-negative finite regional weights")
    ki=oldZone[skin[:,:4]]
    which=ki[np.arange(len(ki)),w.argmax(1)]
    need(np.all((w==0)|(ki==which[:,None])),"mixed panels")
    now[~weights,:4]=0
    for k,z in enumerate(maps):
        keep=weights&(which==k)
        if len(z.row)*len(z.col)==z.stop-z.start:now[keep,:4]=toNear[skin[keep,:4]]
        else:z.assign(skin,now,keep)
    out=src.copy()
    for name in ("rest","prop","planes","driver","sup"):out[name]=src[name][sel].copy()
    for k,z in enumerate(maps):
        sy=((z.stop-z.start)//z.width-1)/(len(z.row)-1)
        out["prop"][slice(*zone[k,:2]),11]/=sy**gravity_power
    oldPort=src["ports"]
    if len(oldPort):
        keep=forward[oldPort[:,:2]]>=0
        need(np.all(keep[:,0]==keep[:,1]),"non-matching opening")
        ports=oldPort[keep[:,0]].copy()
        need(len(ports)>=2,"insufficient ports")
        for x in ports:
          ends=x[:2]+x[2:4]*(x[4]-1)
          new=forward[x[:2]]
          nd=1+(toNear[ends]-new)*np.sign(x[2:4])
          need(np.all(abs(x[2:4])==1) and abs(nd[0]-nd[1])<=1 and min(nd)>=2,"unmatched pressure strip")
          x[4]=min(nd);x[:2]=new
        out["ports"]=ports
    out.update(skin=now,edges=np.concatenate(spr),rim=np.vstack(neigh),zones=src["zones"] if implicit else zone)
    out["header"]=src["header"].copy()
    out["header"][[0,1,5]]=tgt,len(out["edges"]),len(out["ports"])
    if build_report is not None:build_report.append((total,tgt,sel))
    return out
def convert(data,spec,**kwargs):
    src=read_parts(data)
    need(isinstance(spec,(tuple,list)) and len(src)==len(spec),"one plan per layer")
    out=[]
    for i,(layer,plan) in enumerate(zip(src,spec)):
        ref=int(layer["header"][8])
        need(-1<=ref<i,"parent must be an earlier layer")
        supported=layer['sup'][:,0]
        wall=layer['walls'][:,1]
        bound=int(src[ref]["header"][2]) if ref>=0 else 0
        for table in (supported,wall):
            need(((table>=-1)&(table<bound)).all(),"invalid parent primary display index")
        new=reduce_panel(layer,plan,**kwargs) if plan is not None else layer
        if new is not layer:
            def moves(part):
                bind=part['skin']
                return ((part['prop'][bind[:,:4],8]>0)&(bind[:,4:].view('<f4')>1e-7)).any(axis=1)
            old_free,new_free=moves(layer),moves(new)
            need(np.array_equal(old_free,new_free),
                 f"layer {i}: {int((old_free!=new_free).sum())} display points would change fixed/free status. Retain rows/columns along the pin boundary")
            need(np.array_equal(new['bind'],layer['bind']),"changed dense reference")
        out.append(new)
    return encode(out)
if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser()
    p.add_argument('profile',type=Path);p.add_argument('recipe',type=Path);p.add_argument('output',type=Path)
    opt=p.parse_args();data=opt.profile.read_bytes();recipe=json.loads(opt.recipe.read_text('utf-8-sig'))
    result=convert(data,**recipe);parts=read_parts(result)
    need(len(result)>0 and not opt.output.exists(),"provide an unused destination")
    with opt.output.open("xb")as f:f.write(result)
    print("controls",sum(int(p["header"][0])for p in parts),"display",sum(int(p["header"][2])+int(p["header"][3])for p in parts))
