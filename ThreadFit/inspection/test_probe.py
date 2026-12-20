"""Offline export, geometry round trip and rejection checks (standard library + numpy)."""
from pathlib import Path
import base64,json,re,sys,tempfile,zlib
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from probe_mesh import build
def main():
    x=np.array([[0.,1.,0.],[1.,1.,0.],[1.,0.,0.]],'f')
    t=np.array([[1,2,0]],'i')
    a=dict(name='one</script>',x=x,tri=t)
    b=dict(name='two',x=x.copy(),tri=t[::-1])
    case=dict(label='first',layers=[a,b],axis=1,at=.1)
    with tempfile.TemporaryDirectory()as d:
        out=Path(d)/'case.html'
        build([case],out)
        html=out.read_text('utf8')
        assert 'one</script>' not in html and '__PAYLOAD__' not in html
        body=html.split('const {title,data,blobs}=',1)[1].split(';\nconst el=',1)[0]
        payload=json.loads(body)
        assert len(payload['blobs'])==2
        layer=payload['data'][0]['layers'][0]
        for field,original in (('pos',x),('idx',t)):
            array=payload['blobs'][layer[field]]
            assert zlib.decompress(base64.b64decode(array))==original.tobytes()
        for params in (dict(tri=t+1),dict(x=x*np.nan),dict(color='bad'),dict(tri=t.astype('f'))):
            try:build([dict(case,layers=[dict(a,**params)])],out)
            except ValueError:continue
            raise AssertionError('invalid mesh was accepted')
    print('OK local slice export, exact arrays, deduplication and invalid meshes')
if __name__=='__main__':main()
