"""Read actual NVN frame telemetry, without treating submission rate as display FPS.

The pinned NXNative-derived runtime's DM_NVN_TSV emits frame/name/value rows.
The ordinary [nvn] on-screen summaries also carry memory and thermal evidence.
Reports describe supplied captures; they are not authenticated device results.
"""
import hashlib
import json
import math
import re
from pathlib import Path

MAX_BYTES=128*1024*1024
MAX_FRAMES=200_000
METRICS={'@frame_ms','@gpu_ms','@presented_ms','@pres_at_ms','@upload_ms','@upload_gpu_ms','@lib_new','@pso_new','@sync_ms','@work_ms','@t_s'}
SCREEN=re.compile(r'\[nvn\] on-screen up to frame (\d+): (\d+) frames, dropped (\d+) \(discarded (\d+)\), p99 ([\d.]+) ms; footprint (-?[\d.]+) MiB; brightness ([\d.]+); thermal (-?\d+)')
FIELDS=('title_id','version','device','os','resolution','scene','settings_id','target_fps','capture_kind','engine','revision','outcome')
MATCH_FIELDS=('title_id','version','device','os','resolution','scene','settings_id','target_fps','capture_kind')


def metadata(value):
    if not isinstance(value,dict) or set(value)!=set(FIELDS):
        raise ValueError('Metadata must contain exactly: '+', '.join(FIELDS))
    m=dict(value)
    for k in FIELDS:
        if k=='target_fps':continue
        if not isinstance(m[k],str) or not re.fullmatch(r'[A-Za-z0-9 ._:+/-]{1,96}',m[k]):
            raise ValueError('Invalid metadata: '+k)
    if not re.fullmatch(r'[0-9A-F]{16}',m['title_id']) or not re.fullmatch(r'v\d+',m['version']):
        raise ValueError('Use uppercase title ID and v-number')
    if type(m['target_fps']) is not int or m['target_fps'] not in (30,40,60,120):
        raise ValueError('Target FPS must be 30, 40, 60 or 120')
    if m['capture_kind'] not in ('gameplay','synthetic') or m['outcome'] not in ('completed','crashed','boot_failed','unknown'):
        raise ValueError('Invalid capture kind or outcome')
    return m


def load_metadata(path):
    path=Path(path)
    if path.stat().st_size>16384:raise ValueError('Metadata too large')
    return metadata(json.loads(path.read_text(encoding='utf-8')))


def read_lines(path):
    path=Path(path)
    if path.stat().st_size>MAX_BYTES:raise ValueError('Capture exceeds 128 MiB')
    total=0
    with path.open('rb') as f:
        while True:
            raw=f.readline(65537)
            if not raw:break
            total+=len(raw)
            if len(raw)>65536 or total>MAX_BYTES:raise ValueError('Capture exceeds line/size limit')
            yield raw


def stats(values):
    if not values:return None
    v=sorted(values)
    q=lambda p:v[max(0,math.ceil(len(v)*p)-1)]
    return {'samples':len(v),'mean_ms':round(math.fsum(v)/len(v),4),
            'p50_ms':q(.50),'p95_ms':q(.95),'p99_ms':q(.99),'max_ms':v[-1]}


def profile(trace,meta,*,warmup=120,log=None):
    m=metadata(meta)
    if type(warmup) is not int or not 0<=warmup<=10000:raise ValueError('Invalid warmup frame count')
    frames={}; digest=hashlib.sha256();header=False
    for raw in read_lines(trace):
        digest.update(raw)
        line=raw.decode('utf-8').strip()
        if not line or line.startswith('#'):continue
        if not header:
            if line!='frame\tname\tvalue':raise ValueError('Expected NVN TSV frame/name/value header')
            header=True;continue
        parts=line.split('\t')
        if len(parts)!=3:raise ValueError('Malformed NVN TSV row')
        f,k,val=parts
        if k not in METRICS:continue
        if not re.fullmatch(r'\d{1,12}',f):raise ValueError('Invalid frame number')
        frame=int(f);v=float(val)
        if not math.isfinite(v) or abs(v)>1e12:raise ValueError('Invalid telemetry value')
        if k=='@presented_ms':
            if v<0 and v!=-1:raise ValueError('Invalid presentation interval')
        elif v<0:raise ValueError('Negative timing/counter')
        if k in ('@lib_new','@pso_new') and not v.is_integer():raise ValueError('Fractional creation count')
        row=frames.setdefault(frame,{})
        if len(frames)>MAX_FRAMES:raise ValueError('Too many frames')
        if k in row:raise ValueError('Duplicate metric for frame; select a single capture')
        row[k]=v
    if not header:raise ValueError('Missing NVN TSV header')
    ids=sorted(f for f,row in frames.items() if '@frame_ms' in row)
    # Select the explicit submission-frame window; late GPU/presentation rows
    # are joined by original frame ID, not their position in the file.
    selected=ids[warmup:]
    rows=[frames[f] for f in selected]
    budget=1000/m['target_fps']
    positive=[r['@presented_ms'] for r in rows if r.get('@presented_ms',0)>0]
    discard=sum(r.get('@presented_ms')==-1 for r in rows)
    unknown=len(rows)-len(positive)-discard
    intervals=stats(positive)
    known=len(positive)+discard
    # Missing/dropped-adjacent intervals can bias a mean: report only an
    # interval-derived rate, not whole-session FPS, and withhold it on gaps.
    rate=round(1000*len(positive)/math.fsum(positive),3) if positive and not discard and not unknown else None
    contiguous=bool(selected) and selected[-1]-selected[0]+1==len(selected)
    timings={key[1:]:stats([r[key] for r in rows if key in r])
             for key in ('@frame_ms','@gpu_ms','@work_ms','@sync_ms','@upload_ms','@upload_gpu_ms')}
    summary={'windows':0,'peak_footprint_mib':None,'max_thermal_state':None,'reported_dropped':0,'reported_discarded':0}
    if log is not None:
        seen=set()
        for raw in read_lines(log):
            match=SCREEN.search(raw.decode('utf-8',errors='replace'))
            if not match:continue
            f,n,drop,dis,p99,mem,brightness,thermal=match.groups()
            f,n,drop,dis,thermal=map(int,(f,n,drop,dis,thermal))
            if f in seen or not n or dis>drop or drop>n:raise ValueError('Invalid or repeated on-screen summary')
            seen.add(f)
            # These are upstream windows from the entire log, NOT warmup-trimmed.
            summary['windows']+=1
            summary['reported_dropped']+=drop;summary['reported_discarded']+=dis
            if float(mem)>=0:summary['peak_footprint_mib']=max(summary['peak_footprint_mib'] or 0,float(mem))
            if thermal>=0:summary['max_thermal_state']=max(summary['max_thermal_state'] or 0,thermal)
    enough=len(rows)>=300 and contiguous and known>=.95*len(rows) and len(positive)>=285
    return {'schema':1,'metadata':m,'trace_sha256':digest.hexdigest(),'warmup_frames':warmup,
            'frame_count':len(rows),'contiguous_frames':contiguous,
            'capture_quality':'adequate_samples' if enough else 'insufficient_samples',
            'budget_ms':budget,'on_screen':{'intervals':intervals,'interval_derived_fps':rate,
                'known_presentations':known,'discarded':discard,'unknown':unknown,
                'late_intervals_over_1_5_budget':sum(v>1.5*budget for v in positive),
                'over_budget_intervals':sum(v>budget+0.25 for v in positive)},
            'timings':timings,'shader_libraries_created':int(sum(r.get('@lib_new',0) for r in rows)),
            'pipelines_created':int(sum(r.get('@pso_new',0) for r in rows)),
            'whole_log_summary':summary,'device_execution_authenticated':False,
            'note':'Supplied capture only. Missing presentation intervals are not estimated. Memory and thermal summaries cover the supplied log, not the trimmed frame window.'}


def compare(base_trace,base_meta,candidate_trace,candidate_meta,*,warmup=120):
    a=profile(base_trace,base_meta,warmup=warmup)
    b=profile(candidate_trace,candidate_meta,warmup=warmup)
    mismatches=[k for k in MATCH_FIELDS if a['metadata'][k]!=b['metadata'][k]]
    if mismatches:raise ValueError('Unmatched comparison: '+', '.join(mismatches))
    if a['trace_sha256']==b['trace_sha256']:raise ValueError('Comparison requires two different captures')
    reasons=[]
    for tag,r in [('baseline',a),('candidate',b)]:
        if r['capture_quality']!='adequate_samples':reasons.append(tag+' has insufficient presentation evidence')
        if r['metadata']['outcome']!='completed':reasons.append(tag+' did not complete the test')
    if a['metadata']['capture_kind']!='gameplay':reasons.append('synthetic capture cannot establish gameplay improvement')
    if a['frame_count']!=b['frame_count']:reasons.append('capture windows contain different frame counts')
    def delta(key):
        aa=a['on_screen']['intervals'];bb=b['on_screen']['intervals']
        return round(bb[key]-aa[key],4) if aa and bb else None
    return {'schema':1,'baseline':a,'candidate':b,'comparison_eligible':not reasons,
            'limitations':reasons,'presentation_delta_ms':{'mean':delta('mean_ms'),'p95':delta('p95_ms'),'p99':delta('p99_ms')},
            'discarded_delta':b['on_screen']['discarded']-a['on_screen']['discarded'],
            'overall_superiority_verified':False,'stable_release_verified':False}
