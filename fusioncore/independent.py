"""Independent input inspection. No source checkout, download or game execution."""
from pathlib import Path
import re, tempfile
from .build import BuildError, prepare
from .game_compat import npdm_id, nso_id
from .nup_input import Nup


def inspect_input(source, title, version, *, nup_dest=None):
    source=Path(source).resolve()
    if not re.fullmatch(r'[0-9A-Fa-f]{16}',title) or not re.fullmatch(r'v(?:0|[1-9]\d*)',version):
        raise BuildError('Enter a 16-digit title ID and v<number> update.')
    title=title.upper()
    if not source.exists():raise BuildError('Game input does not exist.')
    result={'backend':'nxfusion_independent','title_id':title,'version':version,'platform':{'01':'Switch','04':'Switch 2'}.get(title[:2],'unknown'),'status':'inspection_only','game_ipa_supported':False,'playable_verified':False,'identity_verified':False,'modules':{},'warnings':[]}
    if source.is_dir() and not (source/'base').is_dir():
        nups=[p for p in source.iterdir() if p.is_file() and p.suffix.lower()=='.nup']
        if nups:
            if len(nups)!=1:raise BuildError('Select one NUP file, not a folder with multiple NUPs.')
            source=nups[0]
    if source.is_file() and source.suffix.lower()=='.nup':
        with Nup(source) as nup:result.update(nup.inspect(title,version,nup_dest,allow_exefs_only=True))
        if not result['romfs_declared']:result['warnings'].append('BUILD BLOCKED: no declared RomFS in selected update or base. ExeFS-only analysis is possible, not a game IPA. Use a complete dump.')
        result['warnings'].append('Available versions: '+', '.join(f"{v} (ExeFS {d['exefs_declared']}, RomFS {d['romfs_declared']})" for v,d in result['version_details'].items()))
        result['warnings'].append('Selected ExeFS hashes and program ID verified; RomFS, DLC and gameplay are not verified.')
        return result,nup_dest
    if source.is_dir() and (source/'base').is_dir():
        base=source/'base';chosen=base if version=='v0' else source/'updates'/version[1:]
        if not chosen.is_dir():raise BuildError('Selected update does not exist in this dump.')
        if npdm_id(base/'exefs/main.npdm')!=title or npdm_id(chosen/'exefs/main.npdm')!=title:raise BuildError('Dump program ID differs from selected title.')
        if not (chosen/'romfs').is_dir():raise BuildError('Selected dump version has no complete RomFS directory.')
        root=chosen/'exefs';result['identity_verified']=True;result['kind']='dump'
    elif source.is_dir() or source.name in ('main','main.nso'):
        root=source if source.is_dir() else source.parent
        if (root/'ExeFS').is_dir():root=root/'ExeFS'
        elif (root/'exefs').is_dir():root=root/'exefs'
        result['kind']='exefs'
        if (root/'main.npdm').is_file():
            if npdm_id(root/'main.npdm')!=title:raise BuildError('ExeFS program ID differs from selected title.')
            result['identity_verified']=True
    else:raise BuildError('Independent inspection supports extracted ExeFS, complete dump folders and unencrypted NUP v1 ExeFS. NSP/XCI extraction is not implemented.')
    main=root/'main' if (root/'main').is_file() else root/'main.nso'
    if not main.is_file():raise BuildError('No extracted main executable found. Independent NSP/XCI extraction is not implemented.')
    for p in sorted(root.iterdir()):
        if p.is_file() and re.fullmatch(r'(?:main|sdk|rtld|subsdk\d+)(?:\.nso)?',p.name):
            name=p.name.removesuffix('.nso')
            if name in result['modules']:raise BuildError('Duplicate executable module: '+name)
            result['modules'][name]=nso_id(p)
    if not result['identity_verified']:result['warnings'].append('No NPDM: title identity is user-supplied, not verified.')
    result['warnings'].append('Module header checks are not proof of gameplay compatibility.')
    return result,root


def prepare_input(source,title,version,out,log=print):
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='nxfusion-exefs-',dir=out) as tmp:
        result,root=inspect_input(source,title,version,nup_dest=Path(tmp))
        log('[NXFusion Core] Independent preparation; no external runtime required.')
        job=prepare(root,title,version,out,log)
        from .build import dump_json
        dump_json(job/'input-audit.json',result)
        return job
