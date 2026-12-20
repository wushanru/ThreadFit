"""Pack cloth surface constraints from a DRF3 definition + drawing topology.
Weld UV copies through MSH1's split map. Keep trims in barycentric attachment space.
Never choose a garment by its name and never discard edges using recorded motions.
"""
import json,hashlib,time,shutil,math
from pathlib import Path
import numpy as np
from threadfit_materials import codec
def topology(m,main):
    split=np.asarray(m['split'])
    indices=np.r_[np.arange(m['n'],dtype='i'),split][m['tri']]
    tri=indices[indices.max(1)<main]
    paired=np.sort(np.column_stack([tri.ravel(),np.roll(tri,1,1).ravel()]),1)
    if not len(paired):return np.empty((0,2),'i')
    k=np.unique(paired[:,0].astype('int64')*main+paired[:,1])
    u=np.column_stack((k//main,k%main)).astype('i')
    return u[u[:,0]!=u[:,1]]
def cook(profile,mesh,to,*,extension=.043,allowance=.000035,passes=5,properties=None):
    """To avoid accidental replacement, use a new destination stem (no suffix)."""
    ti=time.perf_counter_ns();p=Path(profile);m=Path(mesh);out=Path(to)
    if out.suffix:raise ValueError('Choose a destination stem, without suffix')
    out.parent.mkdir(parents=True,exist_ok=True)
    dst=out.with_suffix('.bytes');ms=out.with_suffix('.mesh.bytes');audit=out.with_suffix('.recipe.json')
    if any(q.exists()for q in [dst,ms,audit]):raise FileExistsError(out)
    parts=codec.read(p);meshes=codec.read_mesh(m)
    opts={}if properties is None else properties
    if set(opts)-set(range(len(parts))):raise ValueError('Unknown material layer')
    record=[]
    for i,layer in enumerate(parts):
        md=[q for q in meshes if q['part']==i]
        if not md or any(q['n']!=len(layer['bind'])for q in md):raise ValueError('Unmatched topology')
        n=len(layer['skin'])
        prop=opts.get(i,{})
        if not prop.get('enabled',True):continue
        limit=prop.get('extension',extension);extra=prop.get('allowance',allowance);sweeps=prop.get('passes',passes)
        if not (0<=limit<=2 and 0<=extra<=.05 and isinstance(sweeps,int) and 1<=sweeps<=6):raise ValueError('Bad strain policy')
        links=np.vstack([topology(q,n)for q in md])
        if 'stretch'in layer:
            pairs,previous,fraction,slack=layer['stretch']
            links=np.vstack([links,pairs])
            limit=min(limit,fraction);extra=min(extra,slack)
            sweeps=max(sweeps,previous)
        if not len(links):continue
        hashes=np.unique(links.min(1).astype('int64')*n+links.max(1))
        links=np.column_stack([hashes//n,hashes%n]).astype('i')
        rest=layer['bind'];norm=np.linalg.norm(rest[links[:,0]]-rest[links[:,1]],axis=1)
        links=np.ascontiguousarray(links[norm>=1.e-7])
        if len(links)>8*n:raise ValueError('Too many embedded surface constraints')
        if len(links):layer['stretch']=links,sweeps,limit,extra
        record.append(dict(layer=i,edges=len(links),skipped_zero=int(np.sum(norm<1.e-7)),extension=limit,allowance=extra,passes=sweeps))
    sha=lambda a:hashlib.sha256(a.read_bytes()).hexdigest()
    original=[sha(p),sha(m)]
    codec.write(dst,parts)
    shutil.copyfile(m,ms)
    info={'schema':'threadfit.surface.1','sources':original,'output':[sha(dst),sha(ms)],'layers':record}
    info['elapsed_ms']=(time.perf_counter_ns()-ti)*1.e-6
    audit.write_text(json.dumps(info,indent=1),'utf8')
    return info