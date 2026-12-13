"""Detect identity from own unencrypted input, never filenames or guessed IDs."""
from pathlib import Path
import re
from .build import BuildError
from .game_compat import npdm_id
from .package_identity import input_files, SUFFIXES
from .nup_input import Nup, NONE, program_id


def detect(source, title='', version='', *, game=True, allow_indexed_nup=False):
    source=Path(source).resolve(); title=title.strip().upper(); version=version.strip().lower()
    if title and not re.fullmatch(r'[0-9A-F]{16}',title):raise BuildError('Optional title ID must be 16 hexadecimal digits.')
    if version not in ('','auto') and not re.fullmatch(r'v(?:0|[1-9]\d*)',version):raise BuildError('Update must be Auto or v<number>.')
    explicit=version not in ('','auto'); requested=version if explicit else None
    ids={}; details={}
    if source.is_dir() and not (source/'base').is_dir():
        candidates=list(input_files(source, {'.nup'}))
        if candidates and any(input_files(source, SUFFIXES)):
            raise BuildError('Select the NUP file directly or separate the package files.')
        if len(candidates)>1:raise BuildError('Choose one NUP file, not a folder containing multiple NUPs.')
        if candidates:source=candidates[0]
    if source.is_file() and source.suffix.lower()=='.nup':
        with Nup(source) as n:
            details=n.version_details()
            for v,(exe,rom) in n.packages.items():
                if exe==NONE:continue
                nodes=n.children(exe)
                if b'main.npdm' in nodes:
                    ids[v]=program_id(n.read(nodes[b'main.npdm'],1024*1024))
                details[v]['main_present']=b'main' in nodes or (not game and b'main.nso' in nodes)
            if requested and requested in details and game:n.require_game_data(requested)
        kind='nup'
    elif source.is_dir() and (source/'base').is_dir():
        if any(input_files(source, SUFFIXES | {'.nup'})):raise BuildError('Choose a clean extracted dump folder or select one NUP file directly.')
        paths={'v0':source/'base'}
        if (source/'updates').is_dir():
            for p in (source/'updates').iterdir():
                if p.is_dir() and re.fullmatch(r'\d+',p.name):
                    if not re.fullmatch(r'[0-9]{1,10}',p.name) or int(p.name)>0xffffffff:
                        raise BuildError('Invalid numeric update directory. Expected a 32-bit version.')
                    v='v'+str(int(p.name))
                    if v in paths:raise BuildError('Duplicate numeric dump update: '+v)
                    if p.name!=v[1:]:raise BuildError('Use canonical numeric update folder names without leading zeros: '+p.name)
                    paths[v]=p
        for v,p in paths.items():
            ex=p/'exefs';meta=ex/'main.npdm'
            if meta.is_file():ids[v]=npdm_id(meta)
            details[v]={'exefs_declared':ex.is_dir(),'romfs_declared':(p/'romfs').is_dir(),'main_present':(ex/'main').is_file()}
        if 'v0' not in ids:raise BuildError('Dump needs base/exefs/main.npdm to identify the game.')
        kind='dump'
    elif not game and source.exists():
        root=source if source.is_dir() else source.parent
        for folder in ('ExeFS','exefs'):
            if (root/folder).is_dir():root=root/folder;break
        meta=root/'main.npdm'
        if meta.is_file():
            actual=npdm_id(meta)
            if title and title!=actual:raise BuildError('NPDM program ID differs from optional title ID.')
            title=actual
        if not title:raise BuildError('Loose NSO has no NPDM title identity. Supply a title ID for analysis only.')
        return {'source':source,'title':title,'version':requested or 'v0','versions':[requested or 'v0'],'details':{},'kind':'exefs'}
    else:raise BuildError('Select your own unencrypted NUP or complete extracted game dump (base/ and updates/).')
    if not ids:raise BuildError('No readable main.npdm in any game version. Game identity cannot be inferred.')
    if len(set(ids.values()))!=1:raise BuildError('Base and updates have different program IDs.')
    actual=next(iter(ids.values()))
    if int(actual,16)&0xfff and not (allow_indexed_nup and kind=='nup' and re.fullmatch(r'(?:0100|0400)[0-9A-F]{12}',actual)):
        raise BuildError('Detected program ID is not a base game title ID.')
    if title and title!=actual:raise BuildError(f'Optional title ID {title} differs from detected {actual}. Clear it or select the intended game.')
    eligible=[v for v in ids if details[v].get('main_present') and (not game or details[v]['romfs_declared'])]
    eligible.sort(key=lambda v:int(v[1:]),reverse=True)
    summary=', '.join(f"{v} (ExeFS {'yes' if d['exefs_declared'] else 'no'}, RomFS {'yes' if d['romfs_declared'] else 'no'})" for v,d in details.items())
    if requested and requested not in eligible:raise BuildError(f'Selected update {requested} is missing executable or game data. Available: {summary}')
    if not eligible:raise BuildError('No complete game version with required executable and '+('RomFS. ' if game else 'NPDM. ')+'Available: '+summary)
    return {'source':source,'title':actual,'version':requested or eligible[0],'versions':[requested] if requested else eligible,'details':details,'kind':kind}
