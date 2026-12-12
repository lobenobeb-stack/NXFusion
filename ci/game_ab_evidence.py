"""Identify private Apple game builds and reject mismatched A/B test pairs.
No game bytes, keys, logs or URLs are copied into the manifest.
This is package provenance, not proof of gameplay or a signed attestation.
"""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from ci.apple_build_evidence094 import job_root, read_report, package_evidence, write_report

PIN = 'e8d2567d3dd701c332b00a2ec93dfd542aecb2df'
BLOB = 'ea2f624c12223aab7bdbc3d5a08196f91a0c9e3b'
FILES = {'ios': ('game.ipa', 'ipa_structurally_valid'),
         'mac-app': ('game.app.zip', 'app_structurally_valid')}


def match(value, pattern, name):
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise ValueError('Invalid or missing '+name)
    return value


def require(condition, message):
    if not condition:
        raise ValueError(message)


def build_manifest(report, package, commit, requested_mode):
    match(commit, r'[0-9a-f]{40}', 'NXFusion commit')
    require(requested_mode in ('baseline', 'fusion'), 'Unknown requested renderer')
    target = report.get('target')
    require(isinstance(target, str) and target in FILES, 'Unknown target')
    filename, status = FILES[target]
    require(report.get('status') == status and package.get('filename') == filename,
            'Package does not match a successful structural validation')
    require(report.get('engine_pin') == PIN, 'Unexpected upstream engine')
    title = match(report.get('title_id'), r'[0-9A-F]{16}', 'title ID')
    version = match(report.get('version'), r'v[0-9]+', 'game version')
    inp = report.get('input_manifest') or {}
    inp_sha = match(inp.get('sha256'), r'[0-9a-f]{64}', 'input identity')
    require(type(inp.get('bytes')) is int and inp['bytes'] > 0, 'Invalid input size')
    tool = report.get('toolchain') or {}
    require(tool.get('compile_link_metal_passed') is True and tool.get('metal_lock_matched') is True,
            'Apple toolchain was not verified')
    # Compare tool versions, not absolute SDK locations or arbitrary raw messages.
    tool_id = {k: hashlib.sha256(match(tool.get(k), r'[^\x00]{1,4096}', k).encode()).hexdigest()
               for k in ('xcode', 'metal', 'sdk_version')}
    g = report.get('production_graphics') or {}
    require(g.get('mode') == requested_mode and g.get('pin') == PIN and g.get('source_blob') == BLOB,
            'Renderer evidence differs from requested engine')
    overlay = None
    if requested_mode == 'fusion':
        require(g.get('source_overlay_applied') is True and g.get('original_blob') == BLOB,
                'Candidate overlay not confirmed in build report')
        overlay = {k: match(g.get(k), r'[0-9a-f]{'+str(n)+'}', k)
                   for k,n in (('patched_blob',40),('header_sha256',64),('overlay_sha256',64))}
        require(overlay['patched_blob'] != BLOB, 'Candidate source did not change')
    else:
        require(not g.get('source_overlay_applied') and g.get('header_sha256') is None and g.get('overlay_sha256') is None,
                'Baseline contains candidate overlay evidence')
    p3r = report.get('p3r_compatibility')
    # Bind the exact special-case source overlay, when used, in BOTH variants.
    persona = None
    if p3r is not None:
        require(isinstance(p3r,dict) and p3r.get('rewrite_verified') is True, 'Persona rewrite evidence incomplete')
        persona = {k: match(p3r.get(k), r'[0-9a-f]{64}', k) for k in ('patch_sha256','gate_sha256')}
    require(type(package.get('bytes')) is int and package['bytes'] > 0, 'Empty package')
    return {'schema':1, 'commit':commit, 'engine_pin':PIN, 'source_blob':BLOB,
            'title_id':title, 'version':version, 'target':target,
            'input_sha256':inp_sha,'input_bytes':inp['bytes'], 'toolchain_identity':tool_id,
            'persona_overlay':persona, 'mode':requested_mode, 'overlay':overlay,
            'package':{'filename':filename,'bytes':package['bytes'],
                       'sha256':match(package.get('sha256'),r'[0-9a-f]{64}','package digest')},
            'gameplay_verified':False}


def read_json(path):
    with Path(path).open('rb') as f:
        raw=f.read(1024*1024+1)
    require(len(raw)<=1024*1024,'Oversized manifest')
    data=json.loads(raw)
    require(isinstance(data,dict),'Invalid manifest')
    return data


def verify_package(manifest, directory):
    require(manifest.get('schema')==1,'Unknown manifest schema')
    actual=package_evidence(Path(directory))
    require(manifest.get('package')=={k:actual[k] for k in ('filename','bytes','sha256')},'Package checksum or size mismatch')


def compare(baseline,candidate):
    require(baseline.get('schema')==candidate.get('schema')==1,'Unknown manifest schema')
    require(baseline.get('mode')=='baseline' and candidate.get('mode')=='fusion','Expected baseline then fusion')
    require(baseline.get('overlay') is None and isinstance(candidate.get('overlay'),dict),'Missing candidate overlay')
    for k in ('commit','engine_pin','source_blob','title_id','version','target','input_sha256','input_bytes','toolchain_identity','persona_overlay'):
        require(k in baseline and k in candidate and baseline[k]==candidate[k], 'A/B mismatch: '+k)
    require(baseline.get('engine_pin')==PIN and baseline.get('source_blob')==BLOB,'Unreviewed engine')
    require(baseline['package']['sha256']!=candidate['package']['sha256'], 'Identical packages: candidate difference not demonstrated')
    return {'paired_builds':True, 'gameplay_verified':False, 'title_id':baseline['title_id'],
            'version':baseline['version'], 'target':baseline['target'], 'commit':baseline['commit']}


def record(env):
    root=job_root(env);dest=root/'deliverable'
    require(dest.is_dir() and not dest.is_symlink(),'Invalid deliverable directory')
    report=read_report(root)
    actual=package_evidence(dest)
    manifest=build_manifest(report,actual,env.get('GITHUB_SHA'),env.get('NXFUSION_TEXTURE_ENGINE'))
    write_report(dest/'package-integrity.json',actual)
    write_report(dest/'game-ab-manifest.json',manifest)
    print('Private A/B package provenance recorded:',manifest['mode'])


def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='action',required=True)
    s.add_parser('record');c=s.add_parser('compare');c.add_argument('baseline',type=Path);c.add_argument('fusion',type=Path)
    a=p.parse_args()
    if a.action=='record':record(os.environ);return
    b=read_json(a.baseline/'game-ab-manifest.json');f=read_json(a.fusion/'game-ab-manifest.json')
    verify_package(b,a.baseline);verify_package(f,a.fusion)
    print(json.dumps(compare(b,f),indent=2))
    print('Matched build pair. Actual gameplay tests still required.')

if __name__=='__main__':
    try:main()
    except (OSError,ValueError,RuntimeError,TypeError,KeyError,AttributeError) as e:
        raise SystemExit('A/B validation failed: '+str(e)) from None
