"""Read-only engine input report. Refuse an incompatible shader chain."""
import argparse, json, re
from pathlib import Path
PINS=json.loads(Path(__file__).with_name('pins.json').read_text())

def audit(engine, chain):
    engine=Path(engine)
    if not engine.is_dir():raise ValueError('Engine input directory missing')
    if chain!=PINS['mobile_chain']:raise ValueError('Shader chain mismatch: do not mix translator and host')
    profile=engine/'dm/games/040091C0232EE000/game.tsv'
    rows=profile.read_text(encoding='utf-8').splitlines() if profile.is_file() else []
    registered=any(s.startswith('build\tv262144\t') and 'main=d6c415c3d1ff71490b10784f46ec5c2a' in s for s in rows)
    # Archive can contain only runtime data, not a full renderer source tree.
    sources=[engine/'dm/gfx/nvn/nvn_mtl.m',engine/'dm/gfx/tex/nvn_fmt_mtl.c',engine/'dm/gfx/tex/nvn_bc2astc.c']
    present=[p for p in sources if p.is_file()]
    text='\n'.join(p.read_text(encoding='utf-8',errors='replace') for p in present)
    return {'shader_chain':chain,'chain_matches':True,'persona3_reload':{'title_id':'040091C0232EE000','profile_present':profile.is_file(),'registered_v262144_main':registered,'iphone_boot_verified':False,'known_blocker':'62 GiB guest virtual reservation vs documented 4.375 GiB alias window'},'texture_source':{'files_examined':len(present),'native_bc_marker':'supportsBCTextureCompression' in text,'astc_marker':bool(re.search(r'BC2ASTC|bc2astc|DM_NO_BC_ASTC',text,re.I)),'hardware_verified':False},'bundled_profile_count':sum(1 for p in (engine/'dm/games').glob('*/game.tsv') if p.is_file()),'latest_upstream_chain':PINS['reviewed_latest_chain'],'latest_engine_compatible':False,'gameplay_verified':False}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('engine');p.add_argument('--chain',required=True);p.add_argument('--out',type=Path);a=p.parse_args()
    try:r=audit(a.engine,a.chain);s=json.dumps(r,indent=2)+'\n';print(s,end='');a.out.write_text(s) if a.out else None
    except (OSError,ValueError) as e:p.exit(1,f'Audit stopped: {e}\n')
