"""Check the actual pinned Mac host and Studio game network exports with no account or game."""
from pathlib import Path
import subprocess
import sys
import tempfile

from fusioncore import mac077, network


def check(root):
    rev = subprocess.check_output(['git', '-C', root, 'rev-parse', 'HEAD'], text=True).strip()
    if rev != mac077.PIN:
        raise ValueError('Unexpected network runtime revision')
    with tempfile.TemporaryDirectory() as tmp:
        for mode in ('off', 'lan', 'online'):
            folder = Path(tmp) / mode
            folder.mkdir()
            output = network.export_game_network(root, folder/'env.txt', mode)
            if output.read_text() != 'DM_NETWORK=' + mode + '\n':
                raise ValueError('Network mode export failed')
    tests = root / 'dm/host/tests'
    programs = ('t_net_loopback', 't_net', 't_net_resolve', 't_ldn', 't_lan_discovery')
    subprocess.run(['make', 'GAME=0100152000022000', '-j3', *['build/' + p for p in programs], 'ssl'],
                   cwd=tests, timeout=300, check=True)
    for program in programs:
        for args in ([[], ['--online']] if program == 't_net' else [[]]):
            subprocess.run([tests/'build'/program, *args], cwd=tests, timeout=60, check=True)


if __name__ == '__main__':
    check(Path(sys.argv[1]).resolve())
