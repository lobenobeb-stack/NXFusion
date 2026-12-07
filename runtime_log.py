"""Extract fixed numeric and identifier fields from a guest log, never raw log lines."""
import argparse
import json
import re
from pathlib import Path


def analyze(lines, expected_commit=None):
    if expected_commit is not None and not re.fullmatch(r'[0-9a-f]{40}', expected_commit):
        raise ValueError('Expected commit must be a full lowercase Git SHA')
    result = dict(engine_revision=None, shader_chain=None, profile_id=None, gpu=None, revision_matches=None,
                  last_frame=None, frame_time_p50_ms=None, frame_time_p95_ms=None, max_frame_ms=None,
                  peak_gpu_mb=None, minimum_headroom_mb=None, red_lines=0, gpu_fault_lines=0,
                  memory_warning_count=0, critical_memory_count=0, thermal_peak=None,
                  graphics_verified=False, gameplay_verified=False)
    for line in lines:
        m=re.search(r'\[dm\] build: commit ([a-f0-9]{7,40})(\+dirty)?, shader chain ([a-f0-9]{6,64}), profile ([A-Fa-f0-9]{16})',line)
        if m:
            # A concatenated log is summarized only for its latest boot.
            result = analyze((), expected_commit)
            result.update(engine_revision=m[1]+(m[2] or ''), shader_chain=m[3], profile_id=m[4].upper(), revision_matches=expected_commit.startswith(m[1]) if expected_commit else None)
        m=re.search(r'Metal device (Apple (?:A\d{1,2}|M\d{1,2})(?: Pro| Max| Ultra)? GPU)\b',line)
        if m: result['gpu']=m[1]
        m=re.search(r'timing up to frame (\d+): frame time p50 (\d+(?:\.\d+)?) / p95 (\d+(?:\.\d+)?) / max (\d+(?:\.\d+)?) ms',line)
        if m:
            result.update(last_frame=int(m[1]),frame_time_p50_ms=float(m[2]),frame_time_p95_ms=float(m[3]))
            result['max_frame_ms']=max(result['max_frame_ms'] or 0,float(m[4]))
        m=re.search(r'memory up to frame \d+: resident \d+ MB, GPU allocated (\d+) MB.*headroom to the system memory limit (\d+) MB',line)
        if m:
            result['peak_gpu_mb']=max(result['peak_gpu_mb'] or 0,int(m[1]))
            prev=result['minimum_headroom_mb']; result['minimum_headroom_mb']=min(prev,int(m[2])) if prev is not None else int(m[2])
        m=re.search(r'memory pressure events warn (\d+), critical (\d+)',line)
        if m:
            result['memory_warning_count']=max(result['memory_warning_count'],int(m[1])); result['critical_memory_count']=max(result['critical_memory_count'],int(m[2]))
        m=re.search(r'on-screen up to frame \d+:.*; thermal ([0-3])\b',line)
        if m: result['thermal_peak']=max(result['thermal_peak'] or 0,int(m[1]))
        if '[RED]' in line: result['red_lines']+=1
        if re.search(r'GPU (?:address )?fault|MTLCommandBufferErrorDomain',line,re.I): result['gpu_fault_lines']+=1
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('log',type=Path); p.add_argument('--expected-commit'); a=p.parse_args()
    try:
        with a.log.open(encoding='utf-8',errors='replace') as f: print(json.dumps(analyze(f,a.expected_commit),indent=2))
    except (OSError,ValueError) as exc: p.exit(1,str(exc)+'\n')
