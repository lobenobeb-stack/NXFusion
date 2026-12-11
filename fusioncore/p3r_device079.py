"""Summarize a local Persona 3 Reload device log without exposing its contents."""
import argparse,json,re
from pathlib import Path

def diagnose(text):
    # Require explicit runtime marker, never infer success from a build log.
    matches=re.findall(r"\[mem\] Unreal's engine region: ([0-9.]+) GB asked, ([0-9.]+) GB of address space",text)
    region=[{'requested_gib':float(a),'granted_gib':float(b)} for a,b in matches]
    low=text.lower()
    return {'region_adjustment_observed':bool(region),'region_observations':region[-10:],
        'memory_pressure_indicators':any(x in low for x in ('jetsam','memory pressure','out of memory','cannot allocate memory')),
        'shader_failure_indicators':any(x in low for x in ('missing shader','shader compile failed','rt failed')),
        'gpu_failure_indicators':any(x in low for x in ('gpu fault','metal command buffer error','mtlcommandbuffererror')),
        'playable_verified':False,'note':'Indicators only; absence is not proof of success. Inspect the local device log and gameplay.'}

def main():
    p=argparse.ArgumentParser();p.add_argument('log',type=Path);a=p.parse_args()
    if a.log.stat().st_size>64*1024*1024:p.error('Use a local log smaller than 64 MiB')
    print(json.dumps(diagnose(a.log.read_text(encoding='utf-8',errors='replace')),indent=2))
if __name__=='__main__':main()
