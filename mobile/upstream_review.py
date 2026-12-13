"""Read-only upstream compatibility review; never replace engine code."""
import argparse, json, re, urllib.request
from pathlib import Path
PINS=json.loads(Path(__file__).with_name('pins.json').read_text())
REPOS={'native':'seedds/nxnative','adapter':'LNPANDY/NX2Apple','builder':'Absenti/iBuilder'}

def request(url):
    req=urllib.request.Request(url,headers={'User-Agent':'NXFusion-upstream-audit'})
    with urllib.request.urlopen(req,timeout=40) as r:data=r.read(2*1024*1024+1)
    if len(data)>2*1024*1024:raise ValueError('Oversized response')
    return data

def sha(value):
    if not isinstance(value,str) or not re.fullmatch(r'[0-9a-f]{40}',value):raise ValueError('Invalid upstream commit')
    return value

def chain(data):
    m=re.findall(rb'^#define DMSH_CHAIN "([0-9a-f]{12})"$',data,re.M)
    if len(m)!=1:raise ValueError('Unexpected shader-chain header')
    return m[0].decode()

def review(fetch=request):
    heads={name:sha(json.loads(fetch(f'https://api.github.com/repos/{repo}/commits/main'))['sha']) for name,repo in REPOS.items()}
    native_chain=chain(fetch(f'https://raw.githubusercontent.com/seedds/nxnative/{heads["native"]}/dm/gfx/nvn/dmsh_chain.h'))
    adapter_native=sha(fetch(f'https://raw.githubusercontent.com/LNPANDY/NX2Apple/{heads["adapter"]}/.upstream-ref').decode().strip())
    adapter_chain=chain(fetch(f'https://raw.githubusercontent.com/seedds/nxnative/{adapter_native}/dm/gfx/nvn/dmsh_chain.h'))
    return {'schema':1,'upstream_heads':heads,'latest_native_chain':native_chain,
            'adapter_native_pin':adapter_native,'adapter_native_chain':adapter_chain,
            'installed_mobile_chain':PINS['mobile_chain'],
            'native_chain_matches':native_chain==PINS['mobile_chain'],
            'adapter_chain_matches':adapter_chain==PINS['mobile_chain'],
            'new_ibuilder_revision':heads['builder']!=PINS['ibuilder'],
            'automatic_engine_install':False,'gameplay_verified':False}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True)
    result=review()
    p.parse_args().out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2))
