"""Fail-closed routing for the beta, pinned CPU BC-decoding branch."""
import argparse
import re
from pathlib import Path

LEGACY_PIN = '9f2a895c56bd62422e901d70e0a982036c876749'
LEGACY_ENGINE = 'nxnative-legacy-a15-a16'  # preserve the existing workflow choice
CPU = {f'a{i}': f'apple-a{i}' for i in (14, 15, 16)}


def check(chip, title, program, game_format):
    if chip not in CPU:
        raise ValueError('Legacy builds require an explicit A14, A15 or A16 chip')
    if not re.fullmatch(r'0100[0-9A-F]{12}', title):
        raise ValueError('Legacy builds require an explicit Switch 1 title ID (0100 series); not Switch 2 support')
    if program not in ('auto', '0'):
        raise ValueError('The pinned legacy builder does not support program selection')
    if game_format not in ('zip', 'nsp', 'xci', 'nsz', 'xcz'):
        raise ValueError('Use a Switch 1 package or ZIP for the pinned legacy builder; NX/NUP excluded')


def check_input(directory):
    if any(p.is_file() and p.suffix.lower() in ('.nx', '.nup') for p in Path(directory).rglob('*')):
        raise ValueError('NX/NUP inside ZIP is not supported by the beta legacy route')


def prepare(project, chip, help_text, docs):
    if chip not in CPU:
        raise ValueError('Explicit legacy chip required')
    for flag in ('--env-file', '--gpu'):
        if not re.search(r'(?<![\w-])'+re.escape(flag)+r'(?![\w-])', help_text):
            raise ValueError('Legacy builder missing '+flag)
    settings = {'DM_PSO_MTL4':'0', 'DM_PSO_PREBUILD':'0', 'DM_OPMODE':'0'}
    # Do not force CPU texture conversion; branch selects the correct path by GPU capability.
    for key in (*settings, 'DM_TEST_NO_BC'):
        if key not in docs:
            raise ValueError('Legacy runtime documentation missing '+key)
    if project.count('-mcpu=apple-a18') != 1:
        raise ValueError('Legacy CPU target mismatch')
    return project.replace('-mcpu=apple-a18', '-mcpu='+CPU[chip], 1), settings


def validate_result(title, profile_id, bundle_id):
    if profile_id != title or title.lower() not in bundle_id.lower():
        raise ValueError('Legacy output did not identify the requested game; refusing mismatched IPA')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('check'); c.add_argument('chip'); c.add_argument('title'); c.add_argument('program'); c.add_argument('game_format')
    d = sub.add_parser('input'); d.add_argument('directory', type=Path)
    a = p.parse_args()
    try:
        if a.cmd == 'check': check(a.chip,a.title,a.program,a.game_format)
        else: check_input(a.directory)
    except ValueError as exc:
        p.exit(1, str(exc)+'\n')
