"""Read-only DRF3 inspection. No DLL, character mesh or motion required.
Show what the ASSET actually declares. Also check final posed geometry in the host!
"""
import argparse,json,hashlib
from pathlib import Path
import numpy as np
try:from .retarget import read_parts,need
except ImportError:from retarget import read_parts,need

def inspect(data):
    parts=read_parts(data)
    out=[]
    for layer,p in enumerate(parts):
        n,ne,m,extra,contacts,vents,slits,regions,inner,iterations,flags=map(int,p["header"][:11])
        need(-1<=inner<layer,"invalid layer order")
        primary=int(parts[inner]['header'][2]) if inner>=0 else 0
        sup=p['sup'][:,0];weight=p['sup'][:,1].copy().view('<f4')
        pin=p['prop'][:,8];walls=p['walls']
        norm=walls[:,2:5].copy().view('<f4')
        need(np.all((walls[:,0]>=0)&(walls[:,0]<m)),"invalid wall vertex")
        need(all(np.all((q>=-1)&(q<primary)) for q in [sup,walls[:,1]]),"invalid support")
        need(all(np.isfinite(q).all() for q in (weight,pin,p['planes'],norm)),"nonfinite data")
        links=(sup>=0)&(weight!=0)
        dense=(walls[:,1]>=0)&(np.linalg.norm(norm,axis=1)>1.e-6)
        v=len(np.unique(walls[dense,0]))
        issues=[]
        if inner>=0:
            if not links.any():issues.append("no_control_link")
            if v==0:issues.append("no_dense_link")
            if links.any() and not (pin[links]>0).any():issues.append("linked_controls_all_pinned")
        out.append(dict(layer=layer,parent=inner,controls=n,primary=m,extras=extra,
            fixed=int(np.sum(pin<=0)),mobile=int(np.sum(pin>0)),linked=int(links.sum()),
            linked_mobile=int(np.sum(links&(pin>0))),linked_display=v,
            wall_records=contacts,linked_walls=int(dense.sum()),self_contact=bool(flags&64),
            openings=slits,inlets=vents,check=issues))
    return dict(sha256=hashlib.sha256(data).hexdigest(),layers=out,
                scope="Asset declarations only. No claim of contact in motion. Check host body, envelopes, other meshes, and post-processing independently.")

def required(report,pairs):
    errors=[]
    for parent,i in pairs:
        need(0<=parent<i<len(report['layers']),"expected indices inner < outer")
        q=report['layers'][i]
        if parent!=q['parent']:errors.append((parent,i,"different_or_missing_parent"))
        else:errors.extend((parent,i,s) for s in q['check'])
    return errors

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("asset",type=Path)
    ap.add_argument("--require",action="append",nargs=2,metavar=("INNER","OUTER"),type=int,default=[],
                    help="Demand both control and display links for THIS pair; omit for an external contact pass.")
    ap.add_argument("--json",type=Path)
    args=ap.parse_args()
    info=inspect(args.asset.read_bytes())
    print(info["scope"])
    for t in info["layers"]:
        print("#{layer} parent {parent} | fixed {fixed}/{controls} | control links {linked} | display links {linked_display}/{primary} | self {self_contact}".format(**t),*t['check'])
    info["missing"]=required(info,args.require)
    if args.json:
        with args.json.open("x",encoding="utf-8") as f:json.dump(info,f,indent=2)
    if info["missing"]:raise SystemExit("Missing requested asset links: "+str(info["missing"]))
