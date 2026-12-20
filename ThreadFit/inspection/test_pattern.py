"""Pattern-space support links. Run from the project root."""
import numpy as np
import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from inspection.layers import build
from inspection.inspect_fit import inspect,required
from threadfit_materials import codec
from threadfit_materials.pattern import link_pattern

def reject(re,fun):
    try:fun()
    except ValueError as ex:
        assert re in str(ex),ex
    else:raise AssertionError(re+' should be rejected')

def test():
    p,tri=build(False)
    def plane(a):return a[:,(0,2)]
    def call(t=tri[0],**kw):
        kwargs=dict(inner_uv=plane(p[0]['bind']),control_uv=plane(p[1]['rest']),
                    display_uv=plane(p[1]['bind']),normal=(0.,1.,0.),clearance_m=.004)
        return link_pattern(p,0,1,t,**{**kwargs,**kw})
    # Invalid links must never mutate inputs. Even a failed second half.
    reject('normal',lambda:call(normal=(0,0,0)))
    reject('inside',lambda:call(normal=[0,-1,0]))
    reject('reach',lambda:call(reach_m=.003))
    reject('uncovered',lambda:call(display_uv=plane(p[1]['bind'])+.03))
    reject('degenerate',lambda:call(inner_uv=np.zeros((120,2))))
    reject('triangles',lambda:call(t=tri[0]+1))
    duplicate=np.vstack([tri[0][0],tri[0][0]+20])
    uv=plane(p[0]['bind']).copy();uv[20:40]=uv[:20]
    query=np.tile(uv[duplicate[0]].mean(0),(182,1))
    reject('ambiguous',lambda:call(t=duplicate,inner_uv=uv,control_uv=query,display_uv=query))
    assert not {'supports','walls','parent'}&set(p[1])
    a,info=call()
    assert not {'supports','walls','parent'}&set(p[1])
    assert info['controls']==info['display']==182
    assert np.allclose(a['planes'][:,3],.009)
    b,info=call(t=tri[0][::-1,::-1])
    for field in ('supports','walls','planes'):assert a[field].tobytes()==b[field].tobytes(),field
    okay=np.arange(182)%3!=0
    u=plane(p[1]['bind']).copy();u[~okay]=10
    sub,info=call(control_mask=okay,display_mask=okay,control_uv=u,display_uv=u)
    assert len(sub['walls'])==int(okay.sum())==info['controls']
    assert (sub['supports'].copy().view('i')[~okay,0]==-1).all()
    assert np.all(sub['planes'][~okay]==p[1]['planes'][~okay])
    p[1]=sub
    reject('assigned',lambda:call())
    p[1],stats=call(control_mask=~okay,display_mask=~okay)
    # Display vertices need not be physical nodes.
    r=p[2]
    r['bind']=np.concatenate((r['bind'],r['bind'][:4]))
    r['skin']=codec.sample((np.arange(125)%121).reshape(-1,1),np.ones((125,1),'f'))
    p[2],info=link_pattern(p,1,2,tri[1],inner_uv=plane(a['bind']),
       control_uv=plane(r['rest']),display_uv=plane(r['bind']),normal=[0,1,0])
    assert info['display']==125 and info['controls']==121
    with tempfile.TemporaryDirectory() as folder:
        bundle=Path(folder)/'garment.bytes';codec.write(bundle,p)
        test=inspect(bundle.read_bytes())
        assert not required(test,[(0,1),(1,2)])
        assert test['layers'][1]['linked_display']==182
        assert test['layers'][2]['linked']==121
    print('OK pattern support controls 182+121, display 182+125, partial regions, invalid pair refusal')

if __name__=='__main__':test()
