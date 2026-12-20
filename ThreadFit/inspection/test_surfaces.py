"""Two overlapping triangles often cross with no vertex inside the other.
The witness must come from the edges in this example. Also check the clear
case, a forbidden pin, and refitting after moving the supporting garment.
"""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from runtime.surfaces import LayerPair

def verify(dll='ThreadFit'):
    f=np.array([[0,1,2]],np.int32)
    # Triangular bars lie across one another. No projected corner is contained.
    inner=np.array([[-.07,-.01,0],[.07,0,0],[-.07,.01,0]],'f')
    raw=np.array([[-.01,-.07,-.008],[0,.07,-.008],[.01,-.07,-.008]],'f')
    d=np.broadcast_to(np.array([0,0,1],'f'),(3,3))
    with LayerPair(3,f,3,f,name=dll) as contacts:
        for h in [0.,.008,-.05]:
            x=raw.copy()
            out,report=contacts.project(inner+[0,0,h],x,d,gap=.002,search=.025)
            assert np.array_equal(x,raw)
            if h==-.05:
                assert np.array_equal(out,raw),report
            else:
                assert report['edge']>0 and report['point']==0,report
                assert abs(out[:,2].mean()-(h+.002))<1.e-5,report
                y,_=contacts.project(inner+[0,0,h],out,d,gap=.002,search=.025)
                assert np.max(abs(out-y))<1.e-5
        locked,report=contacts.project(inner,raw,d,gap=.002,search=.025,movable=np.zeros(3))
        assert np.array_equal(locked,raw) and report['blocked']>0
    try:LayerPair(3,[[0,1,7]],3,f,name=dll)
    except ValueError:pass
    else:raise AssertionError("Bad face index was accepted")
    print("PASS edge + edge, lock, separated, refit, invalid indices")
if __name__=='__main__':verify(sys.argv[1] if len(sys.argv)>1 else 'ThreadFit')
