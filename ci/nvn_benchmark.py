"""Paired CPU upload and synthetic frame timings against the actual Apple engine pin."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import statistics
import subprocess
import tempfile

from fusioncore import production_graphics as g

ROOT = Path(__file__).resolve().parents[1]
CASES = ((513, 259), (1280, 720), (1920, 1080), (2560, 1440))
FLAGS = ['-O3', '-DNDEBUG']


def build(tree, dest):
    gfx = tree / 'dm/gfx'
    objs = []
    for source in [gfx/'tex/nvn_deswizzle.c', gfx/'nvn/nvn_tex.c']:
        obj = dest.with_suffix('.' + source.stem + '.o')
        subprocess.run(['clang', *FLAGS, '-c', source, '-o', obj], check=True)
        objs.append(obj)
    subprocess.run(['clang++', '-std=c++17', *FLAGS, '-I', gfx/'tex',
                    ROOT/'native/benchmark_nvn.cpp', *objs, '-o', dest], check=True)


def measure(exe, order, frames, w, h, file, stream=False):
    lines = subprocess.check_output([exe, str(order), str(frames), str(w), str(h), file] + (['stream'] if stream else []),
                                    timeout=300, text=True).splitlines()
    startup, peak, scratch = map(int, lines[0].split())
    data = [list(map(int, line.split())) for line in lines[1:]]
    if (len(data) != frames or min(startup, peak, scratch) <= 0 or
            any(len(row) != 2 or min(row) <= 0 for row in data)):
        raise ValueError('Invalid benchmark samples')
    return dict(frame_staging_bytes=scratch, startup_ns=startup, peak_rss_bytes=peak, samples_ns=data)


def summary(runs):
    copy, frame = zip(*(sample for run in runs for sample in run['samples_ns']))
    return dict(median_untile_ms=statistics.median(copy)/1e6, cpu_frames_per_second=1e9/statistics.mean(frame),
                median_frame_ms=statistics.median(frame)/1e6,
                p95_frame_ms=sorted(frame)[math.ceil(len(frame)*.95)-1]/1e6,
                median_startup_ms=statistics.median(r['startup_ns'] for r in runs)/1e6,
                median_peak_rss_bytes=statistics.median(r['peak_rss_bytes'] for r in runs))


def compare(a, b, width, height):
    block_bytes = ((width+3)//4)*((height+3)//4)*16
    sizes = (block_bytes, width*height*4)
    digest = hashlib.sha256()
    with a.open('rb') as x, b.open('rb') as y:
        for _ in range(3):
            for n in sizes:
                left, right = x.read(n), y.read(n)
                if len(left) != n or left != right:
                    raise ValueError('Truncated or mismatched BC3/RGBA output')
                digest.update(left)
        if x.read(1) or y.read(1):
            raise ValueError('Unexpected output length')
    return digest.hexdigest()


def cpu_model():
    if platform.system() == 'Darwin':
        return subprocess.check_output(['sysctl','-n','machdep.cpu.brand_string'],text=True).strip()
    if Path('/proc/cpuinfo').is_file():
        for line in Path('/proc/cpuinfo').read_text().splitlines():
            if line.startswith('model name'):
                return line.partition(':')[2].strip()
    return platform.processor() or platform.machine()


def run(root, trials, frames):
    if not (2 <= trials <= 30 and 6 <= frames <= 2000):
        raise ValueError('Expected 2–30 trials and 6–2000 frames')
    if g.git(root, 'rev-parse', 'HEAD') != g.PIN:
        raise ValueError('Wrong NXNative commit')
    report = dict(workload='Pinned untile and overlay with shared BC3 decoder, plus independent tiled BC3 stream',
                  gameplay_verified=False, reference=g.PIN, fusion=g.git(ROOT,'rev-parse','HEAD'),
                  dirty=bool(g.git(ROOT,'status','--porcelain','--untracked-files=no')),
                  system=platform.platform(), machine=platform.machine(), cpu=cpu_model(),
                  trials=trials, frames_per_trial=frames, flags=FLAGS, compiler=subprocess.check_output(
                      ['clang++','--version'],text=True).splitlines()[0], cases=[])
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        tree = path/'source'
        subprocess.run(['git','clone','--quiet','--shared','--no-checkout',root,tree],check=True)
        g.git(tree,'-c','core.autocrlf=false','checkout','--detach',g.PIN)
        build(tree,path/'baseline')
        report['stream_decoder'] = subprocess.check_output([path/'baseline','--bc3-decoder'], text=True).strip()
        if report['stream_decoder'] not in ('ssse3','scalar'):
            raise ValueError('Unexpected BC3 implementation')
        report['overlay'] = g.install(tree)
        build(tree,path/'fusion')
        for order in (0,1):
            for w,h in CASES:
                modes = ['baseline','fusion','stream']
                runs = {key: [] for key in modes}
                hashes = set()
                for trial in range(trials):
                    for key in modes:
                        exe = path / ('baseline' if key == 'stream' else key)
                        runs[key].append(measure(exe,order,frames,w,h,path/(key+'.raw'),key=='stream'))
                    hashes.add(compare(path/'baseline.raw', path/'fusion.raw',w,h))
                    hashes.add(compare(path/'baseline.raw', path/'stream.raw',w,h))
                    modes = modes[1:] + modes[:1]
                if len(hashes) != 1:
                    raise ValueError('Output differs across trials')
                report['cases'].append(dict(order=['NVN','NVN2'][order],width=w,height=h,output_sha256=hashes.pop(),
                    matched_pixels=3*w*h, frame_staging_bytes={k:v[0]['frame_staging_bytes'] for k,v in runs.items()},
                    summary={k:summary(v) for k,v in runs.items()}, runs=runs))
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--engine', type=Path, required=True)
    p.add_argument('--trials', type=int, default=6)
    p.add_argument('--frames', type=int, default=36)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    result = run(args.engine.resolve(strict=True), args.trials, args.frames)
    args.out.write_text(json.dumps(result, indent=2)+'\n')
    for case in result['cases']:
        print(case['order'],case['width'],case['height'],case['summary'],case['output_sha256'])
