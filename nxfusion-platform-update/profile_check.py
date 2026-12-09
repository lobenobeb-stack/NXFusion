"""Local-only diagnostic for provisional-profile warnings in a builder log."""
import argparse
import json
import re
from pathlib import Path

PROVISIONAL = re.compile(r'\bprovisional\s+(?:game\s+)?profile\b', re.I)


def inspect_log(lines):
    count = sum(bool(PROVISIONAL.search(line)) for line in lines)
    return {
        'profile_status': 'provisional_warning_detected' if count else 'unknown',
        'warning_line_count': count,
        'gameplay_verified': False,
        'recommendation': ('A game-specific profile may be needed. Review title, version and build ID, then test on the device.' if count else 'No provisional-profile phrase detected. This does not establish a matching profile or gameplay compatibility.')
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path)
    args = parser.parse_args()
    with args.log.open(encoding='utf-8', errors='replace') as stream:
        print(json.dumps(inspect_log(stream), indent=2))

if __name__ == '__main__': main()
