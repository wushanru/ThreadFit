"""Control reduction roundtrip, including a differently sampled outer layer."""
from pathlib import Path
import tempfile,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from threadfit_materials import codec
from runtime.binding import Actor
from retarget import convert,read_parts,encode
from layers import build
def reject(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("unsupported conversion succeeded")

def verify(root):
    def convert_pair(panels,recipe,name):
        raw=root/("before"+name+".bytes")
        path=root/("after"+name+".bytes")
        codec.write(raw,panels)
        old=raw.read_bytes()
        result=convert(old,recipe)
        assert encode(read_parts(result))==result
        a=read_parts(old);b=read_parts(result)
        for x,y in zip(a,b):
            assert np.array_equal(x["bind"],y["bind"]) and x["header"][0]>y["header"][0]
            assert np.max(abs(x["skin"][:,4:].view("<f4").sum(1)-y["skin"][:,4:].view("<f4").sum(1)))<2.e-6
            assert np.array_equal(x["walls"],y["walls"])
            if not len(x["zones"]):assert not len(y["zones"])
        path.write_bytes(result)
        with Actor(profile_file=path) as actor:
            for k in range(45):
                actor.step([0.,3.,0.])
            assert all(np.isfinite(x).all() for x in actor.x)
            assert [len(x) for x in actor.x]==[int(x['header'][2]+x['header'][3]) for x in a]
        return old
    for closed in (False,True):
        y,x=np.mgrid[0:13,0:12]
        xyz=np.stack((.15*np.cos(np.pi*x/6),.15*np.sin(np.pi*x/6),1.4-y/25),-1)
        if not closed:xyz[:,:,:2]=np.stack([x/30,x*0],-1)
        p=codec.panel(xyz,closed=closed,pin=y>0)
        r=convert_pair([p],[[[7,6]]],str(closed))
        reject(lambda:convert(r,[[[7,25]]]))
        reject(lambda:convert(r,[[[7,[0,2,1]]]]))
        reject(lambda:convert(r,[]))
        a=read_parts(r)
        a[0]["prop"][3*12+3,8]=0.
        reject(lambda:convert(encode(a),[[[7,6]]]))
        a=read_parts(r)
        a[0]["sup"][0,0]=7
        reject(lambda:convert(encode(a),[[[7,6]]]))
    panels,_=build(True)
    convert_pair(panels,[[[7,6]],[[8,7]],[[7,7]]],"layers")
    print("PASS open, circular, 3 ordered layers, pins, rejected invalid recipes")
if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:verify(Path(d))
