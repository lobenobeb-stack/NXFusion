"""Mac-only registered single-program NUP selection (no provisional profiles)."""
import re
from pathlib import Path
from .build import BuildError


def program_args(source, title):
    """The pinned packer accepts --program for NUP program selection."""
    if Path(source).suffix.lower() != '.nup':
        return []
    if not re.fullmatch(r'(?:0100|0400)[0-9A-F]{12}', title):
        raise BuildError('Invalid registered NUP program ID')
    index = int(title, 16) & 0xfff
    return ['--program', str(index)] if index else []


def matching_version(reader, detected, registered, preferred):
    """Only try complete input versions with registered main IDs.

    A build-ID mismatch can indicate a different revision. An integrity or
    parsing error is not a mismatch: let it fail immediately. An explicitly
    selected version is represented by a single version in detected.
    """
    title = detected['title']
    if not registered or registered.get('id') != title:
        raise BuildError('Exact registered NUP program profile required')
    builds = registered['builds']
    candidates = list(dict.fromkeys(detected['versions']))
    if preferred in candidates:
        candidates.remove(preferred)
        candidates.insert(0, preferred)
    rejected = []
    for version in candidates:
        expected = builds.get(version, {}).get('modules', {})
        if 'main' not in expected:
            continue
        actual = reader.inspect(title, version)['modules']
        if all(actual.get(name) == bid for name, bid in expected.items()):
            return version
        rejected.append(version)
    if rejected:
        raise BuildError('NUP executable build IDs differ from registered profiles: '+', '.join(rejected))
    raise BuildError('No complete input version has a registered main build ID')


def select_nup_version(source, detected, registered, preferred):
    from .nup_input import Nup
    with Nup(source) as reader:
        return matching_version(reader, detected, registered, preferred)
