"""Run the compiled native channel benchmark and publish measured host results."""
import argparse, os, platform, subprocess
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--build-dir',default='native-build');p.add_argument('--out',default='texture-benchmark.txt');a=p.parse_args()
    root=Path(a.build_dir).resolve();name='fusion_channels084_test'+('.exe' if os.name=='nt' else '')
    candidates=[root/'Release'/name,root/name]
    exe=next((x for x in candidates if x.is_file()),None)
    if exe is None:raise SystemExit('Build fusion_channels084_test in Release mode first.')
    r=subprocess.run([str(exe),'benchmark'],check=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',timeout=180)
    report=f'Host: {platform.system()} {platform.machine()}\nCPU texture microbenchmark, 2048x2048; not game FPS\n'+r.stdout
    Path(a.out).write_text(report,encoding='utf-8');print(report,end='')
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf-8') as f:f.write('### Native BC4/BC5 texture benchmark\n\n```text\n'+report+'```\n')
if __name__=='__main__':main()
