"""Inventory engine profiles and identify staged inputs without reading game contents."""
import argparse
import json
import re
from pathlib import Path

TITLE = re.compile(r'[0-9A-F]{16}')
VERSION = re.compile(r'v[0-9]+')


def catalog(engine):
    profiles = []
    for path in sorted((Path(engine) / 'dm' / 'games').glob('*/game.tsv')):
        folder = path.parent.name.upper()
        if not TITLE.fullmatch(folder):
            continue
        rows = [line.split('\t') for line in path.read_text(encoding='utf-8').splitlines()
                if line and not line.startswith('#')]
        fields = {r[0]: r[1] for r in rows if len(r) >= 2 and r[0] != 'build'}
        builds = sorted({r[1] for r in rows if len(r) >= 2 and r[0] == 'build' and VERSION.fullmatch(r[1])}, key=lambda v: int(v[1:]))
        profiles.append({'profile_id': folder, 'title_id': fields.get('title_id', folder),
                         'name': fields.get('name', folder), 'registered_versions': builds,
                         'default_package': fields.get('package'),
                         'id_family_hint': '0400-series' if folder.startswith('0400') else '0100-series' if folder.startswith('0100') else 'other',
                         'device_gameplay_verified_by_nxfusion': False})
    return profiles


def selection(profiles, title='', version='auto'):
    title = title.strip().upper()
    if title and not TITLE.fullmatch(title):
        raise ValueError('Invalid title ID')
    if version != 'auto' and not VERSION.fullmatch(version):
        raise ValueError('Invalid package version')
    matches = [p for p in profiles if title and title in (p['profile_id'], p['title_id'].upper())]
    if not title:
        status = 'auto-detection-pending'
    elif not matches:
        status = 'no-exact-profile-listed'
    elif version == 'auto':
        status = 'profile-listed-version-pending'
    elif any(version in p['registered_versions'] for p in matches):
        status = 'requested-version-listed-build-id-unverified'
    else:
        status = 'requested-version-not-listed'
    return {'requested_title_id': title or None, 'requested_version': version, 'status': status,
            'matching_profiles': matches, 'profile_count': len(profiles),
            '0400_series_count': sum(p['id_family_hint'] == '0400-series' for p in profiles),
            'device_gameplay_verified': False}


def meaningful_entries(directory):
    # Ignore only known packaging artifacts; retain all other entries.
    def ignored(p):
        name = p.name.lower()
        return name in ('.ds_store', 'thumbs.db', 'desktop.ini', '__macosx') or name.startswith('._')
    return sorted(p for p in Path(directory).iterdir() if not ignored(p))


def unwrap_directory(directory):
    directory = Path(directory)
    while True:
        entries = meaningful_entries(directory)
        # Text-only documentation does not identify a second game.
        entries = [p for p in entries if not (p.is_file() and p.suffix.lower() in ('.txt', '.md', '.nfo') and p.name.lower() != 'prod.keys')]
        if len(entries) != 1 or not entries[0].is_dir() or entries[0].is_symlink():
            return directory
        if entries[0].name.lower() in ('base', 'exefs', 'romfs', 'updates', 'dlc'):
            return directory
        directory = entries[0]


def single_nup(directory):
    """Select a single standalone NUP, tolerating packaging metadata, not other games."""
    directory = Path(directory)
    entries = meaningful_entries(directory)
    nups = [p for p in entries if p.is_file() and p.suffix.lower() == '.nup']
    if len(nups) == 1 and all(p == nups[0] or (p.is_file() and p.suffix.lower() in ('.txt', '.md', '.nfo')) for p in entries):
        return nups[0]
    return directory


def profile_policy(result, policy, *, all_titles=False):
    if policy not in ('warn', 'require-profile'):
        raise ValueError('Unknown profile policy')
    title = result.get('requested_title_id') or ''
    if not title or (not all_titles and not title.startswith('0400')):
        return None
    if result['status'] in ('no-exact-profile-listed', 'requested-version-not-listed'):
        message = 'Requested title/version is not listed in the selected engine; experimental port may fail.'
        if policy == 'require-profile':
            raise ValueError(message)
        return message
    return None


def log_status(path):
    if not Path(path).is_file():
        return 'not-recorded'
    text = Path(path).read_text(encoding='utf-8', errors='replace').lower()
    if any(s in text for s in ('provisional game profile', 'no profile registers', 'no game profile')):
        return 'provisional-or-unmatched'
    return 'no-provisional-warning-observed'



def program_index(value):
    if value == 'auto':
        return value
    if not re.fullmatch(r'[0-9]{1,4}', value) or int(value) > 4095:
        raise ValueError('Program must be auto or a decimal index from 0 to 4095')
    return str(int(value))


def build_evidence(path):
    """Summarize actual builder output; never copy raw logs, paths or credentials."""
    path = Path(path)
    result = {'log_present': path.is_file(), 'profile_status': 'not-recorded',
              'profile_id': None, 'last_stage': None, 'gameplay_verified': False}
    if not result['log_present']:
        return result
    provisional = False
    with path.open(encoding='utf-8', errors='replace') as stream:
        for line in stream:
            lower = line.lower()
            if any(x in lower for x in ('provisional game profile', 'no profile registers', 'no game profile')):
                provisional = True
            match = re.search(r'\bgame profile:\s*([0-9a-fA-F]{16})(?=\s|$)', line)
            if match:
                result['profile_id'] = match[1].upper()
                if '(provisional:' in lower:
                    provisional = True
            stage = re.search(r'\[\d+/\d+\]\s+([a-zA-Z][a-zA-Z0-9 _-]{0,60})', line)
            if stage:
                # Only retain recognized stage prefixes, never arbitrary log content.
                label = stage[1].strip().lower()
                for known in ('build id lookup', 'extract', 'check', 'rewrite', 'shader', 'compile', 'pack', 'link', 'xcode', 'prepare'):
                    if label.startswith(known):
                        result['last_stage'] = known
                        break
    result['profile_status'] = ('provisional-or-unmatched' if provisional else
                                'profile-id-observed' if result['profile_id'] else 'profile-not-confirmed')
    return result


def enforce_log(path, policy):
    if policy not in ('warn', 'require-profile'):
        raise ValueError('Unknown profile policy')
    evidence = build_evidence(path)
    if policy == 'require-profile' and evidence['profile_status'] != 'profile-id-observed':
        raise ValueError('Build log does not establish a non-provisional profile; inspect private logs.')
    return evidence

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    c = sub.add_parser('catalog'); c.add_argument('engine', type=Path); c.add_argument('output', type=Path)
    c.add_argument('--title', default=''); c.add_argument('--version', default='auto')
    n = sub.add_parser('input'); n.add_argument('directory', type=Path)
    d = sub.add_parser('directory'); d.add_argument('directory', type=Path)
    k = sub.add_parser('check'); k.add_argument('report', type=Path); k.add_argument('--policy', choices=('warn','require-profile'), default='warn')
    l = sub.add_parser('log'); l.add_argument('path', type=Path)
    e = sub.add_parser('evidence'); e.add_argument('path', type=Path); e.add_argument('--policy', choices=('warn','require-profile'), default='warn')
    i = sub.add_parser('program'); i.add_argument('value')
    a = p.parse_args()
    if a.command == 'input':
        print(single_nup(a.directory))
    elif a.command == 'directory':
        print(unwrap_directory(a.directory))
    elif a.command == 'check':
        try:
            warning = profile_policy(json.loads(a.report.read_text(encoding='utf-8')), a.policy, all_titles=True)
        except ValueError as exc:
            p.exit(1, f'{exc}\n')
        if warning:
            print('::warning::' + warning)
    elif a.command == 'log':
        print(log_status(a.path))
    elif a.command == 'program':
        try: print(program_index(a.value))
        except ValueError as exc: p.exit(1, f'{exc}\n')
    elif a.command == 'evidence':
        try: print(json.dumps(enforce_log(a.path, a.policy), indent=2))
        except ValueError as exc: p.exit(1, f'{exc}\n')
    else:
        profiles = catalog(a.engine)
        a.output.mkdir(parents=True, exist_ok=True)
        result = selection(profiles, a.title, a.version)
        (a.output / 'profile-catalog.json').write_text(json.dumps(profiles, indent=2) + '\n', encoding='utf-8')
        (a.output / 'profile-selection.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        print(f"Profile inventory: {result['profile_count']} entries; {result['0400_series_count']} 0400-series entries (ID hint only).")
        print('Requested profile: ' + result['status'] + '; device gameplay not verified.')


if __name__ == '__main__':
    main()
