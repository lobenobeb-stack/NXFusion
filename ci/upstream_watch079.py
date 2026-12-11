"""Inventory new upstream profiles without executing or automatically adopting code."""
import argparse
import json
import os
import re
import urllib.request
from pathlib import Path

API = 'https://api.github.com/repos/seedds/nxnative/'
PIN = 'e8d2567d3dd701c332b00a2ec93dfd542aecb2df'
GOAL = 1000


def sha(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{40}', value):
        raise ValueError('Invalid upstream object identity')
    return value


def inventory(tree):
    if tree.get('truncated') is not False or not isinstance(tree.get('tree'), list):
        raise ValueError('Incomplete upstream tree; do not report a count')
    records = {}
    for item in tree['tree']:
        m = re.fullmatch(r'dm/games/((?:0100|0400)[0-9A-F]{12})/game\.tsv', item.get('path', ''))
        if not m:
            continue
        ident = m.group(1)
        if item.get('type') != 'blob' or item.get('mode') not in ('100644', '100755') or ident in records:
            raise ValueError('Unexpected profile object: '+ident)
        records[ident] = sha(item.get('sha'))
    if not records:
        raise ValueError('Empty upstream catalog')
    return records


def compare(pinned, candidate, revision):
    revision = sha(revision)
    old, new = set(pinned), set(candidate)
    return {'reviewed_engine': PIN, 'candidate_engine': revision,
            'candidate_profile_directories': len(new),
            'candidate_switch2_directories': sum(x.startswith('0400') for x in new),
            'target_profile_directories': GOAL,
            'remaining_to_target': max(0, GOAL-len(new)),
            'added': sorted(new-old), 'removed': sorted(old-new),
            'changed': sorted(x for x in old&new if pinned[x] != candidate[x]),
            'candidate_requires_review': revision != PIN,
            'automatic_engine_upgrade': False,
            'gameplay_verified_by_this_scan': 0}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('Unexpected redirect from upstream API')


def request(path):
    token = os.environ.get('GITHUB_TOKEN')
    headers = {'Accept': 'application/vnd.github+json', 'User-Agent': 'NXFusion-profile-watch'}
    if token:
        headers['Authorization'] = 'Bearer '+token
    req = urllib.request.Request(API+path, headers=headers)
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=45) as response:
        raw = response.read(32*1024*1024+1)
    if len(raw)>32*1024*1024:
        raise ValueError('Upstream API response exceeds budget')
    return json.loads(raw)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    a=p.parse_args()
    head=sha(request('commits/main')['sha'])
    base=inventory(request('git/trees/'+PIN+'?recursive=1'))
    if len(base)!=586:
        raise ValueError('Reviewed 586-profile baseline differs; inspect upstream tree before proceeding')
    candidate=base if head==PIN else inventory(request('git/trees/'+head+'?recursive=1'))
    result=compare(base,candidate,head)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in ('added','removed','changed')},indent=2))
    print('New:',len(result['added']),'Removed:',len(result['removed']),'Modified:',len(result['changed']))


if __name__=='__main__':
    main()
