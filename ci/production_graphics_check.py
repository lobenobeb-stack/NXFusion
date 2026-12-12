"""Compare original and patched actual upstream CPU texture test on an Apple runner."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
from fusioncore import production_graphics as g


def run(root,out):
    root=Path(root).resolve(strict=True);out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    if g.git(root,'rev-parse','HEAD')!=g.PIN:raise ValueError('Wrong engine pin')
    report={}
    for mode in ('baseline','fusion'):
        selected=g.variant({'NXFUSION_TEXTURE_ENGINE':mode});entry={}
        # Baseline also uses a temporary checkout: no test outputs in canonical engine.
        with tempfile.TemporaryDirectory(prefix='fusion-production-check-') as d:
            job=Path(d);base=job/'baseline'
            subprocess.run(['git','clone','--quiet','--shared','--no-checkout',str(root),str(base)],check=True)
            g.git(base,'config','core.autocrlf','false');g.git(base,'checkout','--detach',g.PIN)
            with g.engine(base,job,selected,entry) as engine:
                test=engine/'dm/gfx/tex/tests'
                with (out/(mode+'.log')).open('w') as f:
                    subprocess.run(['make','-C',str(test),'t_tex'],stdout=f,stderr=subprocess.STDOUT,check=True)
                    subprocess.run([str(test/'t_tex')],stdout=f,stderr=subprocess.STDOUT,check=True)
                entry['upstream_texture_test_passed']=True
            report[mode]=entry
    (out/'upstream-comparison.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--engine',required=True);p.add_argument('--out',required=True);a=p.parse_args();run(a.engine,a.out)
