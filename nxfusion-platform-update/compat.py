"""Offline NXFusion compatibility workbench for owned, extracted game files.
Does not decrypt, compile, sign, or install game data.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys

TITLE = '040091C0232EE000'
OUTER_PIN = 'fcb0de9e603fc980a9439c10b64234a7ef4a151a'
UPSTREAM_PIN = '100a5f2fe9e5ec6425ac80c54e3ea555ca089baf'
LEGACY = {'a13','a14','a15','a16'}
MODERN = {'a17-pro','a18','a19','a20'}
LEGACY_ENV = 'DM_TEX_BC_CPU=1\nDM_NO_BC_ASTC=all\nDM_BC6H_RGB9E5=1\nDM_NVN_TEX_MIP_SKIP=1\n'
MODULE = re.compile(r'(main|sdk|rtld|subsdk[0-9]+)\Z')
HEX32 = re.compile(r'[0-9a-f]{32}\Z')
HEX64 = re.compile(r'[0-9a-f]{64}\Z')
TITLE_RE = re.compile(r'[0-9A-F]{16}\Z')
VERSION_RE = re.compile(r'v[0-9]+\Z')


def identity(title, version, program):
    title = title.upper()
    if not TITLE_RE.fullmatch(title) or not VERSION_RE.fullmatch(version) or not 0 <= program <= 4095:
        raise ValueError('Expected 16-digit title ID, v<number>, and program 0–4095.')
    return title, version, program


def modules(exefs):
    result = {}
    for p in sorted(exefs.iterdir()):
        if not MODULE.fullmatch(p.name):
            continue
        if p.is_symlink() or not p.is_file():
            raise ValueError('Expected regular NSO file: ' + p.name)
        with p.open('rb') as f:
            header = f.read(0x100)
            if len(header) < 0x100 or header[:4] != b'NSO0':
                raise ValueError('Invalid or truncated NSO: ' + p.name)
            bid = header[0x40:0x60].hex()
            if bid == '0'*64:
                raise ValueError('Empty NSO build ID: ' + p.name)
            h = hashlib.sha256(header)
            for block in iter(lambda: f.read(1024*1024), b''):
                h.update(block)
        result[p.name] = {'build_id': bid, 'engine_build_id': bid[:32], 'sha256': h.hexdigest()}
    if 'main' not in result:
        raise ValueError('ExeFS main module not found.')
    return result


def profile_rows(path):
    result = []
    for line in path.read_text(encoding='utf-8').splitlines():
        fields = line.split('\t')
        if not fields or fields[0] != 'build' or len(fields) < 4:
            continue
        ids = {}
        for item in fields[3:]:
            if '=' not in item:
                continue
            mod, bid = item.split('=', 1)
            bid = bid.lower()
            if MODULE.fullmatch(mod) and HEX32.fullmatch(bid):
                if mod in ids:
                    raise ValueError('Duplicate module ID in profile build row.')
                ids[mod] = bid
        if 'main' in ids:
            result.append((fields[1], ids))
    return result


def check_profile(profile, version, mods, title=None):
    if profile is None or not profile.is_file():
        return 'missing_profile'
    if title is not None:
        vals = [line.split('\t',1)[1].strip().upper() for line in profile.read_text(encoding='utf-8').splitlines() if line.startswith('program_id\t')]
        if vals != [title]:
            return 'profile_program_identity_unconfirmed'
    candidates = [(v, ids) for v, ids in profile_rows(profile) if v == version]
    if not candidates:
        return 'unregistered_version'
    # Require all recorded modules AND all observed executable modules to match.
    actual = {m: x['engine_build_id'] for m, x in mods.items()}
    return 'exact_recorded_module_match' if any(ids == actual for _, ids in candidates) else 'module_mismatch_or_incomplete_evidence'


def diagnose(lines):
    patterns = {
        'provisional_profile': r'\bprovisional\s+(?:game\s+)?profile\b',
        'unregistered_version': r'\bnot a version\b|\bderived profile\b',
        'memory_pressure': r'\bjetsam\b|\bmemory pressure\b|\bout of memory\b|\ballocation failed\b',
        'shader_or_pipeline': r'(?:shader|metallib|pipeline).{0,90}(?:failed|error|missing|unsupported)|(?:failed|error|missing|unsupported).{0,90}(?:shader|metallib|pipeline)',
        'texture_format': r'(?:texture|\bBC[1-7]\b|\bASTC\b).{0,90}(?:unsupported|failed|error)|(?:unsupported|failed|error).{0,90}(?:texture|\bBC[1-7]\b|\bASTC\b)',
        'missing_runtime_service': r'\bunimplemented\b|\bunknown (?:service|svc|command)\b',
        'fatal_crash': r'\bSIGABRT\b|\bSIGSEGV\b|\bEXC_BAD_ACCESS\b|\bCRASH sig=',
    }
    rules = {k: re.compile(v,re.I) for k,v in patterns.items()}
    counts = dict.fromkeys(rules,0)
    for line in lines:
        for k, rule in rules.items():
            counts[k] += bool(rule.search(line))
    return {'signal_counts': counts, 'root_cause_confirmed': False, 'gameplay_verified': False}


def inspect(exefs, title, version, program, profile=None):
    title, version, program = identity(title,version,program)
    mods = modules(exefs)
    return {'title_id_user_supplied':title,'version_user_supplied':version,'program_user_supplied':program,
            'target_game': 'Persona 3 Reload (retail)' if title == TITLE else 'other_or_unconfirmed',
            'reference_outer_engine_pin':OUTER_PIN,'reference_upstream_pin':UPSTREAM_PIN,
            'modules':mods,'profile_status':check_profile(profile,version,mods,title),
            'profile_provenance':'user supplied; not verified', 'gameplay_verified':False,
            'note':'Header IDs and hashes are observations, not a generated engine profile. Title, version and program must be checked against the actual dump.'}


def save_new(path, data):
    with path.open('x',encoding='utf-8') as f:
        f.write(data)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='cmd',required=True)
    s=sub.add_parser('inspect');s.add_argument('exefs',type=Path);s.add_argument('--title',required=True);s.add_argument('--version',required=True);s.add_argument('--program',type=int,required=True);s.add_argument('--profile',type=Path);s.add_argument('--out',type=Path,required=True)
    d=sub.add_parser('diagnose');d.add_argument('log',type=Path)
    e=sub.add_parser('preset');e.add_argument('chip',choices=sorted(LEGACY|MODERN));e.add_argument('out',type=Path)
    a=p.parse_args()
    if a.cmd=='inspect':
        report=inspect(a.exefs,a.title,a.version,a.program,a.profile)
        save_new(a.out,json.dumps(report,indent=2)+'\n')
        print(report['profile_status']+'; gameplay not verified. Saved local evidence report.')
    elif a.cmd=='diagnose':
        with a.log.open(encoding='utf-8',errors='replace') as f:
            print(json.dumps(diagnose(f),indent=2))
    else:
        save_new(a.out,LEGACY_ENV if a.chip in LEGACY else '# Engine defaults; native BC where supported.\n')
        print('Created separate test preset. No game or existing env file changed.')

if __name__=='__main__':
    try: main()
    except (OSError, ValueError) as exc: sys.exit(str(exc))
