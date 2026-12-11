"""Audit the actual pinned builder profile directories and required additions."""
import argparse, json, re
from pathlib import Path
PIN = 'e8d2567d3dd701c332b00a2ec93dfd542aecb2df'
ADDED = ['0100170008728000', '010048200AFC2000', '01004890117B2000', '01004C000AFDC000', '0100583001DCA000', '01006F0004FB4000', '01007FB013B10000', '010086300486E000', '01008D900B984000', '01008FD004DB6000', '010099801870E000', '01009CE00AFAE000', '01009DC001DB6000', '01009F701688E000', '0100B31015AF8000', '0100B42001DB4000', '0100B9201406A000', '0100B97002B44000', '0100BA8001DC6000', '0100CB9018F5A000', '0100CFD00AFDE000', '0100EB2001DCC000', '0100EBE002B3E000', '0100EE601A408000', '0100EF100AFE6000', '0400152000022000', '04006F8002326000', '0400A3D008C5C000', '0400A71024D16000', '0400B6302227E000']
def audit(root):
    root=Path(root)
    paths={p.parent.name:p for p in (root/'dm/games').glob('*/game.tsv') if re.fullmatch(r'(?:0100|0400)[0-9A-F]{12}',p.parent.name)}
    if len(paths)!=586 or sum(x.startswith('0400') for x in paths)!=47 or not set(ADDED)<=paths.keys():
        raise ValueError('Pinned game profile directory set differs from expected 586 profiles')
    missing=[]
    for title in ADDED:
        rows=paths[title].read_text(encoding='utf-8').splitlines()
        if not any(x.startswith('build\t') and re.search(r'(?:^|\s)main=[0-9a-fA-F]{32}(?:\s|$)',x) for x in rows):missing.append(title)
    if missing:raise ValueError('New profiles without registered main build identity: '+', '.join(missing))
    return {'engine':PIN,'switch_profiles':539,'switch2_profiles':47,'profile_count':586,'added_registered_profiles':ADDED,'gameplay_verified_by_check':0}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--engine',required=True);p.add_argument('--out',required=True);a=p.parse_args()
    result=audit(a.engine);dest=Path(a.out);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print('586 pinned game profile directories; 30 additions checked; gameplay not tested')
