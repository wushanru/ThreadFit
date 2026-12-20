"""Build the standalone page from the MIT sources for the cutting lab."""
from pathlib import Path
import argparse, json, base64, re, gzip, sys, subprocess
root=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument("directory",type=Path,help="New destination")
args=parser.parse_args()
out=args.directory.resolve()
out.mkdir(parents=True,exist_ok=False)
locale=json.loads((root/'locales.json').read_text('utf8'))
def localize(h,cut):
    begin=h.index("<script")
    a,b=h[:begin],h[begin:]
    loc,js=b.split('const data=',1)
    # Only translate known labels. Dynamic simulation inputs remain unchanged.
    if cut:
        old="""if(paused||c.cut_count(7)===c.cut_count(2))$('fps').textContent=paused?'单步待命':'布面休眠'"""
        new="""const sleeping=!paused&&c.cut_count(7)===c.cut_count(2)
   $('state').textContent=paused?'已暂停':sleeping?'布面休眠':'实时解算'
   if(paused||sleeping)$('fps').textContent=paused?'单步待命':'—'"""
        if old not in js: raise ValueError("Check version of cut/studio.js")
        js=js.replace(old,new).replace('if(now-lastData>430||paused&&refresh)', 'if(now-lastData>430||paused&&refresh||lastSleep!==(c.cut_count(7)===c.cut_count(2))||paused!==lastPause)').replace('let lastCam=null','let lastCam=null,lastSleep=false,lastPause=false').replace('const sleeping=!paused&&','lastSleep=c.cut_count(7)===c.cut_count(2);lastPause=paused;const sleeping=!paused&&')
    def change(m):
        label=m[1]; texts=[label]+locale[label]
        return json.dumps(texts,ensure_ascii=False,separators=(',',':'))+'[typeof TF_LANG==="undefined"?0:TF_LANG]'
    js=re.sub(r"""'([^'\n]*[\u4e00-\u9fff][^'\n]*)'""",change,js)
    if cut:
        js=js.replace("new Option(m.name+'　·　'+m.feel,j)", "new Option(TF_TR(m.name)+' · '+TF_TR(m.feel),j)")
    if cut: a=a.replace('<title>','<link rel="icon" href="data:,"><title>',1)
    header=(root/'languages.html').read_text('utf8').replace('__WORDS__',json.dumps(locale,ensure_ascii=False,separators=(',',':')))
    lic=(root/'LICENSE').read_text('utf8')+'\n'+(root/'THIRD-PARTY.txt').read_text('utf8')
    notice=''
    a=a.replace('<aside>','<aside>\n'+header+'\n',1)
    a=a.replace('<!doctype html>','<!doctype html>\n<!--\n'+lic.replace('-->','-- >')+'\n'+notice+'\n-->\n',1)
    return a+loc+'const data='+js
cut=out/'cut.html'
subprocess.run([sys.executable,'-B',str(root/'ThreadFit/cut/make.py'),str(cut)],check=True)
cut.write_text(localize(cut.read_text('utf8'),True),encoding='utf8',newline='\n')
print('Built',out)
