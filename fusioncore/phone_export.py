"""Export a completed standalone IPA, not a shared-shell framework or installer."""
import json, shutil, tempfile, re
from pathlib import Path
from .build import BuildError, verify_build_artifact, sha

def export(artifact, destination,log=print):
    artifact=Path(artifact).resolve(strict=True)
    destination=Path(destination).resolve(strict=True)
    if not destination.is_dir() or artifact.suffix.lower()!='.ipa':
        raise BuildError('Choose a completed IPA and an existing export folder.')
    log('[Export] Verifying the original build report and entire IPA payload')
    record=verify_build_artifact(artifact,artifact.parent/'build-report.json')
    title=record.get('title_id')
    if not isinstance(title,str) or not re.fullmatch(r'(0100|0400)[0-9A-F]{12}',title):
        raise BuildError('Missing verified build title.')
    version=record.get('version')
    if not isinstance(version,str) or not re.fullmatch(r'v[0-9]{1,10}',version):
        raise BuildError('Missing verified build version.')
    if shutil.disk_usage(destination).free < record['ipa']['bytes']+16*1024*1024:
        raise BuildError('Not enough storage for the IPA export.')
    folder=Path(tempfile.mkdtemp(prefix=f'NXFusion-{title}-{version}-',dir=destination))
    target=folder/f'{title}-{version}.ipa'
    try:
        shutil.copyfile(artifact,target)
        if sha(target)!=record['ipa']['sha256'] or target.stat().st_size!=record['ipa']['bytes']:
            raise BuildError('Exported IPA fingerprint differs from the verified build.')
        manifest={'schema':1,'title_id':title,'version':version,'kind':'standalone_ipa',
                  'filename':target.name,'sha256':record['ipa']['sha256'],'bytes':target.stat().st_size,
                  'gameplay_verified':False,'signature_verified':False,'shared_shell_compatible':False}
        (folder/'transfer.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
        (folder/'README.txt').write_text('This is a standalone iPhone app IPA. Transfer privately and use your authorized signing/install method. Not an importable NXFusion Mobile framework. No keys or raw build logs included.\n',encoding='utf-8')
        log('[Export] Verified copy ready')
        return folder
    except Exception:
        shutil.rmtree(folder)
        raise
