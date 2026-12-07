"""Select an isolated Switch 2 build route. Title prefixes are hints, not format proof."""
import argparse
import re
from pathlib import Path
from compatibility import meaningful_entries

NX18_PIN = '672d855e36cf182402a01ad20d00730eec1712a0'


def auto_engine(chip, title, update, program):
    if chip in ('a14', 'a15', 'a16'):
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


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    a = sub.add_parser('route'); a.add_argument('chip'); a.add_argument('title'); a.add_argument('update'); a.add_argument('program')
    a = sub.add_parser('input'); a.add_argument('directory', type=Path)
    a = sub.add_parser('check'); a.add_argument('engine'); a.add_argument('title'); a.add_argument('program'); a.add_argument('allow_other_metal')
    a = p.parse_args()
    try:
        if a.command == 'route': print(auto_engine(a.chip, a.title, a.update, a.program))
        elif a.command == 'input': print(nx18_input(a.directory))
        else: check_target(a.engine, a.title, a.program, a.allow_other_metal)
    except ValueError as e:
        p.exit(1, f'{e}\n')
