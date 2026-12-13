"""Opt-in public catalog lookup. Title IDs and the user's library stay local."""
import json
import re
from urllib.request import Request, urlopen

from .independent_catalog.catalog import names_from_table, TITLE

PROFILES = 'https://raw.githubusercontent.com/seedds/nxnative/main/dm/games/README.md'
RELEASES = 'https://api.github.com/repos/lobenobeb-stack/NXFusion/releases?per_page=5'
LIMIT = 1024 * 1024


def fetch(url):
    if url not in (PROFILES, RELEASES):
        raise ValueError('Unknown feed')
    with urlopen(Request(url, headers={'User-Agent': 'NXFusion-Studio'}), timeout=12) as r:
        if r.geturl() != url or r.status != 200:
            raise ValueError('Unexpected feed response')
        data = r.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError('Feed too large')
    return data.decode('utf-8')


def lookup(title, get=fetch):
    title = title.strip().upper()
    if title and not TITLE.fullmatch(title):
        raise ValueError('Enter a 16-digit base title ID, or leave it empty.')
    result = []
    try:
        catalog = names_from_table(get(PROFILES))
        if not catalog:
            raise ValueError('Missing profiles')
        result.append(f'{len(catalog)} titles in the public NXNative version table.')
        if title:
            if title in catalog:
                name, version = catalog[title]
                result.append(f'{title} · {name} · {version or "No version given"}')
            else:
                result.append(f'{title} is absent from this table.')
    except (OSError, ValueError, RuntimeError):
        result.append('Profile table unavailable. Local profiles are unchanged.')
    try:
        releases = json.loads(get(RELEASES))
        if not isinstance(releases, list):
            raise ValueError('Invalid releases')
        tag = next((r['tag_name'] for r in releases if isinstance(r, dict) and
                    r.get('draft') is False and isinstance(r.get('tag_name'), str) and
                    re.fullmatch(r'[A-Za-z0-9_.-]{1,64}', r['tag_name'])), None)
        result.append(f'Latest public NXFusion tag · {tag}' if tag else 'No public release found.')
    except (OSError, ValueError, RuntimeError):
        result.append('Release feed unavailable.')
    return '\n'.join(result)
