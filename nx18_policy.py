"""Select an isolated Switch 2 build route. Title prefixes are hints, not format proof."""
import argparse
import json
import re
from pathlib import Path
from compatibility import meaningful_entries

NX18_PIN = '672d855e36cf182402a01ad20d00730eec1712a0'


def auto_engine(chip, title, update, program):
    title = title.strip().upper()
    if title and not re.fullmatch(r'[0-9A-F]{16}', title):
        raise ValueError('Invalid title ID')
    if update != 'auto' and update not in ('v589824', 'v720896'):
        raise ValueError('Unknown Sonic update selection')
    if update != 'auto' and title != '01006E001823C000':
        raise ValueError('Sonic-specific update requires the matching title ID')
    if chip in ('a14', 'a15', 'a16'):
        if update != 'auto':
            raise ValueError('Sonic-specific update cannot select the legacy engine')
        if title.startswith('0400'):
            raise ValueError('Switch 2 on legacy A14-A16 is not supported by this automatic route')
        return 'nxnative-legacy-a15-a16'
    if chip not in ('auto', 'a17-pro', 'a17-plus', 'a18', 'a19', 'a20'):
        raise ValueError('Unknown target chip')
    if update in ('v589824', 'v720896'):
        return {'v589824': 'nxnative-sonic-fixed', 'v720896': 'nxnative-sonic-v720896'}[update]
    # NX18 X2.0.2 does not support Switch 2 Edition sibling programs.
    if chip == 'a20' and re.fullmatch(r'0400[0-9A-F]{12}', title) and title.endswith('000') and program in ('auto', '0'):
        return 'nx18-x2-release'
    return 'nxfusion'


def nx18_input(directory):
    """Pass a sole .nx/.nup directly; refuse ambiguous containers instead of guessing."""
    directory = Path(directory)
    entries = meaningful_entries(directory)
    packs = [p for p in entries if p.is_file() and p.suffix.lower() in ('.nup', '.nx')]
    if not packs:
        return directory
    if len(packs) != 1 or any(p != packs[0] and not (p.is_file() and p.suffix.lower() in ('.md', '.txt', '.nfo')) for p in entries):
        raise ValueError('NX18 requires one standalone NX/NUP without other game files; use a separate folder or select the correct container')
    return packs[0]


def check_target(engine, title, program, allow_other_metal):
    if engine.startswith('nx18-'):
        if allow_other_metal == 'true' and engine == 'nx18-x2-release':
            raise ValueError('Pinned NX18 release requires its tested Metal toolchain; use a separate beta engine for an untested compiler')
        if title.startswith('0400') and (not title.endswith('000') or program not in ('auto', '0')):
            raise ValueError('NX18 X2.0.2 does not support Switch 2 Edition sibling programs; select nxfusion for an beta build')


def identification_report(path, title='', version='auto'):
    """Check NX18 X2.0.2 JSON identify events, not a filename or title hint.

    Preserve only bounded metadata, never raw progress, names, or paths.
    Identification does not certify ownership, binary compatibility or gameplay.
    """
    title = title.strip().upper()
    if title and not re.fullmatch(r'[0-9A-F]{16}', title):
        raise ValueError('Invalid title ID')
    if not re.fullmatch(r'auto|v[0-9]{1,10}', version):
        raise ValueError('Invalid version')
    path = Path(path)
    if path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError('NX18 identification output exceeds limit')
    event = None
    with path.open(encoding='utf-8') as stream:
        for line in stream:
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(row, dict) and row.get('ev') == 'identify':
                if event is not None:
                    raise ValueError('NX18 returned multiple identification events')
                event = row
    if event is None:
        raise ValueError('NX18 did not return an identification event')
    actual = event.get('title_id')
    platform = event.get('platform')
    if not isinstance(actual, str) or not re.fullmatch(r'[0-9A-F]{16}', actual):
        raise ValueError('Invalid NX18 title metadata')
    if platform not in ('switch1', 'switch2'):
        raise ValueError('Invalid NX18 platform metadata')
    if title and actual != title:
        raise ValueError('Selected title does not match NX18 identification')
    check_target('nx18-x2-release', actual, 'auto', 'false')
    rows = event.get('versions')
    if not isinstance(rows, list) or not rows or len(rows) > 4096:
        raise ValueError('Invalid or missing NX18 version list')
    versions = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('Invalid NX18 version entry')
        v, build, registered = row.get('version'), row.get('build'), row.get('registered')
        if (not isinstance(v, str) or not re.fullmatch(r'v[0-9]{1,10}', v) or v in versions
                or (build is not None and (not isinstance(build, str) or not re.fullmatch(r'[0-9A-F]{16}', build)))
                or (registered is not None and type(registered) is not bool)):
            raise ValueError('Invalid or duplicate NX18 version metadata')
        versions[v] = {'version': v, 'build': build, 'registered': registered}
    selected = event.get('packs') if version == 'auto' else version
    if not isinstance(selected, str) or selected not in versions:
        raise ValueError('Requested version is missing from NX18 identification')
    profile = event.get('profile')
    if profile is not None and (not isinstance(profile, str) or not re.fullmatch(r'[0-9A-F]{16}', profile)):
        raise ValueError('Invalid NX18 profile identifier')
    return {'title_id': actual, 'platform': platform, 'selected': versions[selected],
            'profile': profile, 'gameplay_verified': False}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    a = sub.add_parser('route'); a.add_argument('chip'); a.add_argument('title'); a.add_argument('update'); a.add_argument('program')
    a = sub.add_parser('input'); a.add_argument('directory', type=Path)
    a = sub.add_parser('check'); a.add_argument('engine'); a.add_argument('title'); a.add_argument('program'); a.add_argument('allow_other_metal')
    a = sub.add_parser('identify'); a.add_argument('log', type=Path); a.add_argument('title'); a.add_argument('version')
    a = p.parse_args()
    try:
        if a.command == 'route': print(auto_engine(a.chip, a.title, a.update, a.program))
        elif a.command == 'input': print(nx18_input(a.directory))
        elif a.command == 'identify': print(json.dumps(identification_report(a.log, a.title, a.version), indent=2))
        else: check_target(a.engine, a.title, a.program, a.allow_other_metal)
    except (ValueError, OSError) as e:
        p.exit(1, f'{e}\n')
