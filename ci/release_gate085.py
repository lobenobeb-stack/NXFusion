"""Check required same-commit CI results. This does not certify game playability."""
import json
import os
import re
import sys
from urllib.parse import urlencode
from urllib.request import Request, urlopen

MATRIX=('ubuntu-latest','windows-latest','xcode-27')
REQUIRED={
    'metal-cache091.yml': ('sdk','gpu'),
    'platform-checks.yml': ('Windows Studio installer','Studio DMG, phone client and device diagnostic'),
    'mobile-nxfusion.yml': ('regression','build'),
    'source-checks.yml': ('source-checks',),
    'core-tests.yml': tuple(f'test ({x})' for x in MATRIX) + ('Pinned NVN renderer and sanitizers',),
    'texture-benchmark.yml': tuple(f'benchmark ({x})' for x in MATRIX),
    'mac-validation.yml': ('apple',),
}

def latest_run(runs, sha, branch):
    matches=[r for r in runs if r.get('head_sha')==sha and r.get('head_branch')==branch
             and r.get('event') in ('push','workflow_dispatch')]
    return max(matches,key=lambda r:(r['created_at'],r['id'],r.get('run_attempt',1)),default=None)

def verify_run(run, jobs, expected):
    if run is None:return 'missing same-commit run'
    if run.get('status')!='completed' or run.get('conclusion')!='success':
        return f"run {run['id']}: {run.get('status')}/{run.get('conclusion')}"
    if not jobs:return 'missing job evidence'
    names={j.get('name'):j for j in jobs}
    if len(names)!=len(jobs):return 'duplicate job names'
    missing=[n for n in expected if n not in names]
    bad=[n for n in expected if n in names and (names[n].get('status')!='completed' or names[n].get('conclusion')!='success')]
    if missing or bad:return f'missing: {missing}; incomplete/failed: {bad}'
    return None

def evaluate(sha,branch,get):
    if not re.fullmatch(r'[0-9a-f]{40}',sha) or not branch:
        raise ValueError('Invalid release revision/branch')
    result={}
    for workflow,expected in REQUIRED.items():
        query=urlencode({'head_sha':sha,'branch':branch,'per_page':100})
        payload=get(f'/actions/workflows/{workflow}/runs?{query}')
        if payload.get('total_count',0)>100:raise RuntimeError('Too many runs to select latest safely')
        run=latest_run(payload['workflow_runs'],sha,branch)
        jobs=[]
        if run and run.get('status')=='completed' and run.get('conclusion')=='success':
            jid=int(run['id']);attempt=int(run.get('run_attempt',1))
            j=get(f'/actions/runs/{jid}/attempts/{attempt}/jobs?per_page=100')
            if j.get('total_count',0)>100:raise RuntimeError('Incomplete job inventory')
            jobs=j['jobs']
        reason=verify_run(run,jobs,expected)
        result[workflow]={'passed':reason is None,'reason':reason,'run_id':run['id'] if run else None}
    return {'commit':sha,'branch':branch,'ci_ready':all(x['passed'] for x in result.values()),
            'gameplay_verified':False,'checks':result}

def main():
    repo=os.environ['GITHUB_REPOSITORY'];sha=os.environ['GITHUB_SHA'];branch=os.environ['GITHUB_REF_NAME']
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo):raise ValueError('Invalid repository')
    if os.environ.get('GITHUB_REF_TYPE')!='branch' or branch!=os.environ['DEFAULT_BRANCH']:
        raise RuntimeError('Check the default branch only')
    token=os.environ['GH_TOKEN']
    def get(path):
        request=Request('https://api.github.com/repos/'+repo+path,headers={'Authorization':'Bearer '+token,
           'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28','User-Agent':'NXFusion-release-gate'})
        with urlopen(request,timeout=30) as response:return json.load(response)
    result=evaluate(sha,branch,get)
    print(json.dumps(result,indent=2))
    with open('release-readiness.json','w',encoding='utf-8') as f:json.dump(result,f,indent=2);f.write('\n')
    if not result['ci_ready']:sys.exit('Release checks incomplete. Do not mark stable.')
    print('All required CI jobs passed on this commit. Actual game/device verification is still separate.')

if __name__=='__main__':main()
