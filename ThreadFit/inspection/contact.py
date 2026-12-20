"""Optional offline triangle contact audit. Runs in Blender's background Python.

A pair overlap is an intersection candidate at a sample, not a penetration depth.
Input and output coordinates are Y-up in metres. Data stays local to the generated HTML.
"""
from pathlib import Path
import numpy as np
import sys, json, gzip, base64, hashlib, csv, re

class Audit:
    def __init__(self, title, steps, note='', source='Blender BVH'):
        self.title=str(title)
        self.sequence=None
        self.steps=[str(x) for x in steps]
        if not self.steps:raise ValueError('empty stage list')
        self.source=source
        self.note=note
        self.cases=[]
        self.bank={}
        self.output=[]
        self.history={}

    def store(self, array, dtype):
        a=np.ascontiguousarray(array,dtype=dtype)
        raw=a.tobytes()
        key=hashlib.sha256(raw).digest()
        if key in self.bank:return self.bank[key]
        i=len(self.output)
        self.bank[key]=i
        self.output.append(base64.b64encode(gzip.compress(raw,compresslevel=3,mtime=0)).decode('ascii'))
        return i

    def record(self, key, caption, meshes, pairs, initial=0, angle=None):
        from mathutils.bvhtree import BVHTree
        if not meshes or not pairs or not 0<=initial<len(pairs):raise ValueError('select a mesh pair')
        if any(c['key']==key for c in self.cases):raise ValueError('duplicate case')
        rec=dict(key=key,label=caption,items=[],checks=[],initial=int(initial),angle=angle or [-1.36,.15])
        trees=[];counts=[];memo={}
        for i,m in enumerate(meshes):
            tri=np.asarray(m['tri'])
            xyz=np.asarray(m['xyz'],dtype='<f4')
            if xyz.ndim==2:xyz=xyz[None]
            if xyz.ndim!=3 or xyz.shape[0] not in (1,len(self.steps)) or xyz.shape[2]!=3 or not np.isfinite(xyz).all():
                raise ValueError('expected xyz[stage,vertex,3] or a fixed xyz[vertex,3]')
            if tri.ndim!=2 or tri.shape[1]!=3 or tri.dtype.kind not in 'iu' or tri.size==0 or tri.min()<0 or tri.max()>=xyz.shape[1]:
                raise ValueError('out-of-range or malformed triangle buffer')
            color=m.get('color','#aa7960')
            if not re.fullmatch('#[0-9A-Fa-f]{6}',color):raise ValueError('invalid color')
            rec['items'].append(dict(name=str(m['name']),color=color,f=self.store(tri,'<u4'),v=[self.store(v,'<f4') for v in xyz]))
            t=tri.tolist()
            trees.append([BVHTree.FromPolygons(v.tolist(),t,all_triangles=True,epsilon=0) for v in xyz])
            counts.append(len(tri))
        self.history[key]={}
        for a,b in pairs:
            if a==b or min(a,b)<0 or max(a,b)>=len(trees):raise ValueError('expected two distinct mesh indices')
            title=meshes[a]['name']+' × '+meshes[b]['name']
            if title in self.history[key]:raise ValueError('ambiguous layer labels')
            check=dict(layers=[a,b],hits=[])
            found=[]
            for s,step in enumerate(self.steps):
                u=trees[a][min(len(trees[a])-1,s)]
                v=trees[b][min(len(trees[b])-1,s)]
                token=(id(u),id(v))
                if token not in memo:
                    out=np.asarray(u.overlap(v),dtype=np.int64).reshape(-1,2)
                    if len(out):
                        if out.min()<0 or out[:,0].max()>=counts[a] or out[:,1].max()>=counts[b]:raise ValueError('invalid hit list')
                        out=out[np.lexsort((out[:,1],out[:,0]))]
                    ident=self.store(out,'<u4')
                    memo[token]=[len(out),ident]
                hit=memo[token]
                check['hits'].append(hit);found.append(hit[0])
            self.history[key][title]=found
            rec['checks'].append(check)
        self.cases.append(rec)
        return rec
    def write(self,path):
        path=Path(path)
        if not self.cases:raise ValueError('no samples')
        if path.suffix.lower()!='.html' or any(p.exists() for p in (path,path.with_suffix('.csv'))):
            raise ValueError('choose a new .html and .csv output name')
        template=Path(__file__).with_name('contact_view.html').read_text(encoding='utf8')
        a,b=template.split('<!--DATA-->')
        data=dict(title=self.title,note=self.note,source=self.source,steps=self.steps,cases=self.cases,sequence=self.sequence)
        with path.open('x',encoding='utf8') as f:
            f.write(a)
            f.write('<script type="application/json" id="catalog">'+json.dumps(data,ensure_ascii=False).replace('<','\\u003c')+'</script>')
            for i,encoded in enumerate(self.output):
                f.write('<script type="application/octet-stream" id="d'+str(i)+'">'+encoded+'</script>\n')
            f.write(b)
        def safe_cell(s):
            return ("'"+s) if str(s).lstrip().startswith(('=','+','-','@')) else s
        with path.with_suffix('.csv').open('x',encoding='utf-8-sig',newline='') as f:
            wr=csv.writer(f);wr.writerow(['case','mesh pair']+[safe_cell(k) for k in self.steps])
            for name,groups in self.history.items():
                for pair,n in groups.items():wr.writerow([safe_cell(name),safe_cell(pair),*n])
        print('Wrote',path.name,'samples',len(self.cases),'bytes',path.stat().st_size)
def from_file(path,destination):
    path=Path(path)
    cfg=json.loads(path.read_text('utf-8-sig'))
    audit=Audit(cfg.get('title','层间接触复核'),cfg['steps'],cfg.get('note',''))
    audit.sequence=cfg.get('sequence')
    for sample in cfg['samples']:
        z=(path.parent/sample['input']).resolve()
        if z.suffix.lower()!='.npz' or not z.is_relative_to(path.parent.resolve()):raise ValueError('input must be a local .npz below the config directory')
        with np.load(z,allow_pickle=False) as data:
            meshes=[dict(name=t['name'],color=t['color'],xyz=data[t['xyz']],tri=data[t['tri']]) for t in sample['meshes']]
            audit.record(sample['key'],sample['label'],meshes,sample['pairs'],sample.get('initial',0),sample.get('angle'))
    audit.write(destination)
if __name__=='__main__':
    a=sys.argv[sys.argv.index('--')+1:]
    if len(a)!=2:raise SystemExit('blender -b --factory-startup --python-exit-code 1 -P inspection/contact.py -- samples.json out.html')
    from_file(*a)
