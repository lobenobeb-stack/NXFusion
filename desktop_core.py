"""NXFusion Beta private GitHub build launcher helpers (no secret storage)."""
import hashlib
import json
import re
import subprocess
from pathlib import Path
from nx18_policy import auto_engine
from legacy_policy import check as legacy_check


def repo_name(value):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+', value):
        raise ValueError('Enter a repository as owner/name')
    return value


def gh(*args):
    result = subprocess.run(['gh', *args], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=900)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or 'GitHub CLI failed')
    return result.stdout


def private_repo(repo):
    repo_name(repo)
    if json.loads(gh('repo','view',repo,'--json','isPrivate'))['isPrivate'] is not True:
        raise ValueError('Select your private build repository, not the public source repository')


def dispatch_args(repo, title, chip, fmt, version, runner, preflight, game_sha256=""):
    repo_name(repo)
    title=title.strip().upper()
    if not re.fullmatch(r'(0100|0400)[0-9A-F]{12}',title):
        raise ValueError('Enter the 16-digit base game title ID')
    if not re.fullmatch(r'auto|v[0-9]+',version): raise ValueError('Version must be auto or v<number>')
    if chip not in ('a14','a15','a16','a17-pro','a17-plus','a18','a19','a20'): raise ValueError('Unknown chip')
    if fmt not in ('zip','nsp','xci','nsz','xcz','nx','nup'): raise ValueError('Unknown format')
    if runner not in ('xcode-27','xcode-27-xlarge','nxnative-mac'): raise ValueError('Unknown runner')
    if chip in ('a14','a15','a16'): legacy_check(chip,title,'auto',fmt)
    engine=auto_engine(chip,title,'auto','auto')
    fields={'engine':engine,'target_chip':chip,'game_title_id':title,'game_format':fmt,'game_version':version,'runner':runner,'preflight_only':str(preflight).lower(),'game_profile_policy':'require-profile'}
    if game_sha256:
        if not re.fullmatch(r'[0-9a-f]{64}', game_sha256): raise ValueError('Invalid source SHA-256')
        fields['game_sha256']=game_sha256
    return ['workflow','run','build.yml','--repo',repo,*[x for k,v in fields.items() for x in ('-f',f'{k}={v}')]]


def validate_download(directory):
    root=Path(directory); ipa=root/'nxfusion.ipa'
    report=json.loads((root/'build-report.json').read_text(encoding='utf-8'))
    checksum=(root/'SHA256.txt').read_text(encoding='utf-8').strip().split()
    if len(checksum)!=2 or checksum[1]!='nxfusion.ipa' or not re.fullmatch(r'[a-f0-9]{64}',checksum[0]): raise ValueError('Unexpected checksum format')
    if not ipa.is_file() or ipa.is_symlink(): raise ValueError('IPA missing or unsafe')
    h=hashlib.sha256()
    with ipa.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    if h.hexdigest()!=checksum[0] or report.get('ipa_sha256')!=checksum[0] or report.get('ipa_structure_and_crc_verified') is not True or report.get('ipa_bytes')!=ipa.stat().st_size:
        raise ValueError('Download integrity verification failed')
    return ipa


def download(repo, run_id, destination):
    private_repo(repo)
    if not re.fullmatch(r'[0-9]+',str(run_id)): raise ValueError('Invalid run ID')
    run=json.loads(gh('run','view',str(run_id),'--repo',repo,'--json','conclusion'))
    if run['conclusion']!='success': raise ValueError('Select a successful completed build')
    dest=Path(destination)/f'NXFusion-{run_id}'
    dest.mkdir(parents=True,exist_ok=False)
    gh('run','download',str(run_id),'--repo',repo,'--pattern',f'NXFusion-v0*-beta-*-{run_id}','--dir',str(dest))
    matches=list(dest.rglob("nxfusion.ipa"))
    if len(matches)!=1: raise ValueError("Expected exactly one NXFusion IPA in the downloaded artifact")
    return validate_download(matches[0].parent)
