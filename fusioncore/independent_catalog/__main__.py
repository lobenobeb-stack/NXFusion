import argparse,json
from . import catalog as c
from .snapshot import REVISION
p=argparse.ArgumentParser(description='NXFusion independent reference metadata (not a game runtime)')
p.add_argument('action',choices=['snapshot','sync']);p.add_argument('--out',required=True);p.add_argument('--revision',default=REVISION);p.add_argument('--all-builds',action='store_true',help='Read every individual game.tsv data file (network)')
a=p.parse_args()
if a.action=='snapshot':
    if a.revision!=REVISION or a.all_builds:p.error('Snapshot uses only its embedded revision and title IDs')
    r=c.offline();rev=REVISION
else:
    rev=c.latest() if a.revision=='latest' else a.revision;r=c.sync(rev,all_builds=a.all_builds)
print(json.dumps(c.export(r,rev,a.out),indent=2))
