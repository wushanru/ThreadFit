"""Build local release DLLs. No downloads, no global environment changes."""
from pathlib import Path
import os, subprocess as sp, sys, shutil
ROOT=Path(__file__).resolve().parent
def main():
    if os.name!='nt' or sys.maxsize<2**32:
        raise SystemExit('Use 64-bit Python on Windows x64 with AVX2 and Visual Studio C++ tools.')
    env=os.environ.copy()
    pre=''
    if not (env.get('VSCMD_ARG_TGT_ARCH')=='x64' and shutil.which('cl.exe')):
        pf=Path(env.get('ProgramFiles(x86)','C:/Program Files (x86)'))
        vs=pf/'Microsoft Visual Studio'
        options=[]
        locate=vs/'Installer/vswhere.exe'
        if locate.is_file():
            found=sp.check_output([str(locate),'-latest','-products','*','-requires','Microsoft.VisualStudio.Component.VC.Tools.x86.x64','-property','installationPath','-utf8']).decode('utf-8-sig').strip()
            if found:options.append(Path(found))
        options += [vs/'2022/BuildTools']
        vc=next((p/'VC/Auxiliary/Build/vcvars64.bat' for p in options if (p/'VC/Auxiliary/Build/vcvars64.bat').is_file()),None)
        if not vc:raise SystemExit('Install MSVC x64 C++ + Windows SDK or run in an x64 Native Tools prompt.')
        env['PATH']=os.path.expandvars(r'%SystemRoot%\System32;%SystemRoot%;%SystemRoot%\System32\WindowsPowerShell\v1.0')
        pre='call "'+str(vc)+'" >nul && '
    cmd=pre+'call build-crowd.cmd && call build-accelerated.cmd'
    if '--opengl' in sys.argv:cmd+=r' && cd ..\optional && call build.cmd'
    sp.run(cmd,shell=True,cwd=ROOT/'runtime',env=env,check=True)
    for name in ('ThreadFit','Crowd','Accelerated','Priority'):
        if not (ROOT/'runtime/src'/(name+'.dll')).is_file():raise RuntimeError(name)
    print('ThreadFit build OK')
if __name__=='__main__':main()
