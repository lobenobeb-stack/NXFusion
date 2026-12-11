"""Check the exact registered profile set, never manufacture gameplay evidence."""
import argparse, json, tempfile
from pathlib import Path
from fusioncore import mac077 as mac
from fusioncore.game_compat import profile

def report(root):
    rows=mac.catalog(root)
    eligible=[]
    for row in rows:
        p=profile(root,row['title_id'])
        versions=[v for v,b in p['builds'].items() if 'main' in b['modules']]
        if versions:eligible.append({'title_id':row['title_id'],'name':row['name'],'versions':versions,'gameplay_verified':False})
    return {'engine':mac.PIN,'profile_count':len(rows),'registered_main_build_id_count':len(eligible),'gameplay_verified_count':0,'profiles':eligible}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--min-profiles',type=int,default=100);p.add_argument('--engine');a=p.parse_args()
    with tempfile.TemporaryDirectory(prefix='nxfusion-catalog-') as temp:
        root=mac.verify(Path(a.engine)) if a.engine else mac.fetch(temp);r=report(root)
        out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8')
        print('Registered profile directories:',r['profile_count'],'; profiles with main build ID:',r['registered_main_build_id_count'],'; gameplay verified by this check: 0')
        if r['registered_main_build_id_count']<a.min_profiles:raise SystemExit('Fewer than the required registered profiles with a main build ID')
