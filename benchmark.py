"""Compare reported guest frame times; not a controlled device benchmark."""
import argparse,json
from pathlib import Path
from runtime_log import analyze


def compare(base, candidate):
    for key in ('profile_id','gpu'):
        if not base.get(key) or base[key]!=candidate.get(key):raise ValueError('Logs must report the same '+key)
    a,b=base.get('last_frame'),candidate.get('last_frame')
    if not a or not b or min(a,b)<300 or abs(a-b)/max(a,b)>.05:raise ValueError('Use comparable sessions of at least 300 frames')
    metrics={}
    for k in ('frame_time_p50_ms','frame_time_p95_ms','peak_gpu_mb'):
        x,y=base.get(k),candidate.get(k)
        if isinstance(x,(int,float)) and isinstance(y,(int,float)) and x>0:metrics[k]={'baseline':x,'candidate':y,'reduction_percent':round(100*(x-y)/x,2)}
    if 'frame_time_p95_ms' not in metrics:raise ValueError('Missing frame-time metrics')
    return {'profile_id':base['profile_id'],'gpu':base['gpu'],'metrics':metrics,'baseline_gpu_fault_lines':base.get('gpu_fault_lines'),'candidate_gpu_fault_lines':candidate.get('gpu_fault_lines'),'controlled_benchmark_verified':False,'note':'Match physical device, OS, game version, scene and settings independently; lower frame time alone does not prove graphics accuracy or superiority.'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('baseline',type=Path);p.add_argument('candidate',type=Path);a=p.parse_args()
    try:
        with a.baseline.open(encoding='utf-8',errors='replace') as f:base=analyze(f)
        with a.candidate.open(encoding='utf-8',errors='replace') as f:candidate=analyze(f)
        print(json.dumps(compare(base,candidate),indent=2))
    except (ValueError,OSError) as e:p.error(str(e))
