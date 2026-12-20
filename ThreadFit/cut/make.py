"""Pack a self-contained, offline experiment. Optional local WASM rebuild with Zig 0.13."""
from pathlib import Path
import argparse, base64, json, subprocess
here=Path(__file__).resolve().parent
def main():
    p=argparse.ArgumentParser()
    p.add_argument('output',type=Path)
    p.add_argument('--zig',type=Path,help='Optional path to zig(.exe), tested 0.13.0')
    p.add_argument('--table',action='store_true',help='Pack the flat pattern workspace')
    args=p.parse_args()
    if args.zig:
        subprocess.run([str(args.zig.resolve()),'cc','-x','c++','-std=c++17','-target','wasm32-wasi','-O3','-ffp-contract=off','-mexec-model=reactor','-fno-exceptions','-fno-rtti','-nostdinc++','-DNDEBUG','-Wl,--strip-all','Cut.cpp','-lc','-msimd128','-o','Cut.wasm'],check=True,cwd=here)
    text=(here/('desk.html' if args.table else 'studio.html')).read_text('utf8')
    for name in ('art.js','draw.js','Patterns.js','desk.js','studio.js'):
        text=text.replace('/* '+name+' */',(here/name).read_text('utf8'))
    profiles=json.loads((here.parent/'threadfit_materials/materials.json').read_text('utf8'))['materials']
    text=text.replace('__MATERIALS__',json.dumps(profiles,ensure_ascii=False,separators=(',',':')))
    text=text.replace('__MODULE__',base64.b64encode((here/'Cut.wasm').read_bytes()).decode('ascii'))
    args.output.parent.mkdir(exist_ok=True,parents=True)
    args.output.write_text(text,'utf8',newline='\n')
    print(args.output,len(text.encode('utf8')))
if __name__=='__main__':
    main()
