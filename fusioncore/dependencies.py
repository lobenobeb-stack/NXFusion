"""Verify isolated build tools under the existing per-backend setup lock."""
import json
import re
import subprocess
import sys

from .mac_reliability import _atomic_json

# Run in the tool venv, isolated from cwd and PYTHONPATH. Validate the
# distributions and exercise compiled modules used on the build path.
PROBE = """
import sys
from importlib.metadata import version
for name in sys.argv[1:]:
    version(name)
import capstone, lz4.block, zstandard, fontTools.ttLib, PIL.Image, backports.zstd
if capstone.cs_version()[0] != 5:
    raise RuntimeError('Expected Capstone 5')
if 'unicorn' in sys.argv[1:]:
    import unicorn, PySide6.QtCore
"""


def ensure(python, stamp, expected, env, command, log):
    slot = stamp.parent
    packages = expected['packages']
    names = [re.split('[<>=]', p, maxsplit=1)[0] for p in packages]
    probe = [python, '-I', '-c', PROBE, *names]
    try:
        current = json.loads(stamp.read_text(encoding='utf-8'))
    except (OSError, ValueError, RecursionError):
        current = None
    created = not python.is_file()
    repair = False
    if not created and current == expected:
        try:
            result = subprocess.run(probe, cwd=slot, env=env, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
            if result.returncode == 0:
                return
        except (OSError, subprocess.TimeoutExpired):
            pass
        repair = True
        log('[Setup] Dependency check failed. Repairing the isolated build environment.')
    stamp.unlink(missing_ok=True)
    if created or repair:
        command([sys.executable, '-m', 'venv', python.parent.parent], slot, env, log)
    install = [python, '-m', 'pip', 'install']
    if repair:
        install.append('--force-reinstall')
    command([*install, *packages], slot, env, log)
    command(probe, slot, env, log)
    _atomic_json(stamp, expected)
