"""Recheck the platform outputs and bundle verifiable candidate provenance."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import zipfile

from ci.package_release import ROOT
from fusioncore.release import NAME, VERSION

DOCS = ('LICENSE', 'UPSTREAM-LICENSE.txt', 'THIRD-PARTY-NOTICES.md', 'CANDIDATES.md',
        'LAUNCHER-WORKBENCH.md', 'DEVICE-GPU-VERIFY.md')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check_zip(path, required):
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if (len(names) != len(set(names)) or not set(required).issubset(names)
                or archive.testzip() is not None):
            raise ValueError(f'Invalid archive {path.name}')


def check_source(archive, commit):
    # Compare the archive to the actual Git blobs, including binary assets.
    entries = subprocess.check_output(['git','ls-tree','-rz',commit], cwd=ROOT)
    tracked = {}
    for entry in entries.split(b'\0'):
        if not entry:
            continue
        meta, name = entry.split(b'\t',1)
        mode, kind, oid = meta.split()
        if kind != b'blob' or mode not in (b'100644', b'100755'):
            raise ValueError('Unexpected source entry type')
        tracked[name.decode('utf-8')] = oid.decode('ascii')
    with zipfile.ZipFile(archive) as z:
        if {i.filename for i in z.infolist() if not i.is_dir()} != set(tracked):
            raise ValueError('Archive differs from tracked files')
        for name, oid in tracked.items():
            content = z.read(name)
            blob = f'blob {len(content)}\0'.encode() + content
            if hashlib.sha1(blob, usedforsecurity=False).hexdigest() != oid:
                raise ValueError(f'Archive differs from Git at {name}')
            if name.endswith(('.sh','.command')):
                if b'\r' in content or not (z.getinfo(name).external_attr >> 16) & 0o111:
                    raise ValueError(f'Invalid Unix launcher {name}')


def verify_windows(folder):
    exe = folder / f'{NAME}-Setup.exe'
    payload = folder / f'{NAME}-Full-Studio-Source.zip'
    archive = folder / f'{NAME}-Windows-Setup.zip'
    raw = exe.read_bytes()
    offset, = struct.unpack_from('<I', raw, 60)
    if raw[:2] != b'MZ' or raw[offset:offset+6] != b'PE\0\0\x64\x86':
        raise ValueError('Expected a native x64 installer')
    check_zip(payload, ['studio.py','bootstrap.py','NXFusion.exe','fusioncore/build_queue.py',
                        'fusioncore/dependencies.py','fusioncore/nup_stream.py','fusioncore/release.py','LICENSE','UPSTREAM-LICENSE.txt'])
    check_zip(archive, [exe.name])
    with zipfile.ZipFile(archive) as z:
        if z.read(exe.name) != raw or payload.read_bytes() not in raw:
            raise ValueError('Installer content mismatch')
    return [exe, payload, archive], ['PE x64', 'embedded Studio payload', 'setup ZIP']


def verify_apple(folder, commit):
    files = [folder / f'{NAME}-macOS-arm64.dmg']
    checks = []
    subprocess.run(['hdiutil', 'verify', files[0]], check=True)
    checks.append('DMG verification')
    for name, app in [('ios-gpu','FusionGPU'), ('aot-device','FusionLinkTest')]:
        ipa = folder / name / (app+'.ipa')
        report = ipa.with_name('build-report.json')
        data = json.loads(report.read_text(encoding='utf-8'))
        check_zip(ipa, [f'Payload/{app}.app/Info.plist', f'Payload/{app}.app/{app}'])
        if (data['commit'] != commit or data['sdk_link_passed'] is not True or
                data['ipa']['sha256'] != digest(ipa) or data['ipa']['bytes'] != ipa.stat().st_size):
            raise ValueError(f'Build report mismatch for {app}')
        files.extend([ipa, report])
        checks.append(app + ' unsigned device package and matching SDK build report')
    return files, checks


def bundle(target, folder):
    folder = Path(folder).resolve()
    commit = subprocess.check_output(['git','rev-parse','HEAD'], cwd=ROOT, text=True).strip()
    if subprocess.check_output(['git','status','--porcelain','--untracked-files=no'],cwd=ROOT):
        raise RuntimeError('Tracked source changed during packaging')
    if target == 'windows':
        files, checks = verify_windows(folder)
        archive = folder / f'{NAME}-source.zip'
        subprocess.run(['git','-c','core.autocrlf=false','-c','core.eol=lf','archive','--format=zip','-o',archive,commit],cwd=ROOT,check=True)
        check_zip(archive, ['studio.py','mobile/pins.json','native/a64_simd_next.hpp','LICENSE'])
        check_source(archive, commit)
        files.append(archive)
        checks.append('Git source blob equality, Unix launch modes and CRC')
    elif target == 'mac-launcher':
        archive = folder / f'{NAME}-Mac-Studio.zip'
        check_zip(archive, ['Start-NXFusion.command','studio.py','bootstrap.py',
                            'fusioncore/nup_stream.py','fusioncore/release.py'])
        with zipfile.ZipFile(archive) as z:
            entry = z.getinfo('Start-NXFusion.command')
            if not (entry.external_attr >> 16) & 0o111 or b'\r' in z.read(entry):
                raise ValueError('Invalid macOS launcher mode or line endings')
            if any(name.lower().endswith(('.cmd','.exe','.bat')) for name in z.namelist()):
                raise ValueError('Unexpected Windows binaries in Mac Studio')
        files, checks = [archive], ['Mac launcher source ZIP, executable mode, LF, CRC']
    elif target == 'mac-dmg':
        files = [folder / f'{NAME}-macOS-arm64.dmg']
        subprocess.run(['hdiutil', 'verify', files[0]], check=True)
        checks = ['DMG verification']
    else:
        files, checks = verify_apple(folder, commit)
    for doc in DOCS:
        files.append(Path(shutil.copyfile(ROOT/doc, folder/doc)))
    records = {}
    for path in files:
        if not path.is_file() or path.is_symlink() or not path.stat().st_size:
            raise ValueError('Missing or empty candidate file')
        records[path.relative_to(folder).as_posix()] = dict(bytes=path.stat().st_size, sha256=digest(path))
    report = folder / 'candidate-report.json'
    report.write_text(json.dumps(dict(schema=1, studio_version=VERSION, source_commit=commit, system=platform.platform(),
                         python=platform.python_version(), target=target, checks_passed=checks,
                         files=records, physical_device_tested=False, gameplay_verified=False),
                         indent=2, sort_keys=True)+'\n', encoding='utf-8')
    checksums = folder / 'SHA256SUMS'
    files.append(report)
    with checksums.open('w', encoding='utf-8', newline='\n') as stream:
        for path in sorted(files):
            stream.write(f'{digest(path)}  {path.relative_to(folder).as_posix()}\n')
    for line in checksums.read_text(encoding='utf-8').splitlines():
        expected, name = line.split('  ',1)
        if digest(folder/name) != expected:
            raise ValueError('Checksum mismatch for '+name)
        print(line)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target',choices=['windows','apple','mac-launcher','mac-dmg'])
    parser.add_argument('--out',default='dist')
    args = parser.parse_args()
    bundle(args.target, args.out)
