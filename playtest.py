"""Maintain a local NXFusion device-test ledger. No game data or raw logs are stored."""
import argparse
import json
import re
from pathlib import Path

GOAL = 1000
OUTCOMES = ('crash', 'boots', 'playable')


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def text_field(value, name, pattern=None):
    if not isinstance(value, str) or not value.strip() or len(value) > 120:
        raise ValueError(f'Invalid {name}')
    value = value.strip()
    if pattern and not re.fullmatch(pattern, value):
        raise ValueError(f'Invalid {name}')
    return value


def record(report, title, device, os_version, outcome, minutes, controls, audio, graphics, save_reload):
    if report.get('ipa_structure_and_crc_verified') is not True:
        raise ValueError('Requires an IPA structure and CRC validated build report')
    from nx18_policy import NX18_PIN
    from legacy_policy import LEGACY_PIN, LEGACY_ENGINE, CPU
    engine = report.get('engine')
    if engine == 'nx18-x2-release':
        if report.get('engine_commit') != NX18_PIN or report.get('runtime_family') != 'nx18' or report.get('overlay_applied') is not False:
            raise ValueError('Invalid isolated NX18 release report')
    elif engine == LEGACY_ENGINE:
        if report.get('engine_commit') != LEGACY_PIN or report.get('runtime_family') != 'nxnative' or report.get('overlay_applied') is not False or report.get('target_chip_requested') not in CPU:
            raise ValueError('Invalid legacy engine report')
    elif report.get('overlay_applied') is not True:
        raise ValueError('Requires a validated NXFusion overlay or pinned alternate engine report')
    title = text_field(title.upper(), 'title ID', r'[0-9A-F]{16}')
    selected = report.get('profile_selection', {}).get('requested_title_id')
    observed = report.get('profile_evidence', {}).get('profile_id')
    if observed and observed.upper() != title:
        raise ValueError('Title does not match the observed profile')
    if selected and selected.upper() != title and not observed:
        raise ValueError('Title does not match the requested build')
    if outcome not in OUTCOMES or type(minutes) is not int or not 0 <= minutes <= 1440:
        raise ValueError('Invalid test outcome or duration')
    checks = dict(controls=controls, audio=audio, graphics=graphics, save_reload=save_reload)
    if any(type(v) is not bool for v in checks.values()):
        raise ValueError('Checks must be booleans')
    if outcome == 'playable' and (minutes < 30 or not all(checks.values())):
        raise ValueError('Playable requires 30 minutes and all four checks')
    return dict(title_id=title, device=text_field(device, 'device'), os=text_field(os_version, 'OS'),
                outcome=outcome, minutes=minutes, checks=checks,
                game_version=text_field(report.get('game_version'), 'game version'),
                builder_version=text_field(report.get('builder_version'), 'builder version', r'\d+\.\d+'),
                engine_commit=text_field(report.get('engine_commit'), 'engine commit', r'[0-9a-f]{40}'),
                ipa_sha256=text_field(report.get('ipa_sha256'), 'IPA digest', r'[0-9a-f]{64}'),
                evidence='tester-reported', profile_status=report.get('profile_log_status', 'unknown'))


def key(r):
    return tuple(r[k] for k in ('title_id','device','os','game_version','builder_version','engine_commit','ipa_sha256'))


def merge(rows, new):
    # Latest observation for the exact same build and device replaces the earlier one.
    return sorted([r for r in rows if key(r) != key(new)] + [new], key=key)


def summarize(rows, commit, builder_version, device=None):
    rows = [r for r in rows if r.get('engine_commit') == commit and r.get('builder_version') == builder_version and (device is None or r.get('device') == device)]
    playable = {r['title_id'] for r in rows if r.get('evidence') == 'tester-reported' and r.get('outcome') == 'playable' and r.get('minutes', 0) >= 30 and all(r.get('checks', {}).get(k) is True for k in ('controls','audio','graphics','save_reload'))}
    # Conflicting observations are visible and excluded from the conservative count.
    failures = {r['title_id'] for r in rows if r.get('outcome') == 'crash'}
    passed = playable - failures
    return dict(goal=GOAL, engine_commit=commit, builder_version=builder_version, device=device,
                tested_unique_titles=len({r['title_id'] for r in rows}), playable_reported_unique_titles=len(passed),
                remaining=max(0, GOAL-len(passed)), conflicting_titles=sorted(playable & failures),
                playable_titles=sorted(passed), independently_verified=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest='cmd', required=True)
    a = s.add_parser('record'); a.add_argument('ledger', type=Path); a.add_argument('report', type=Path)
    for opt in ('title','device','os'): a.add_argument('--'+opt, required=True)
    a.add_argument('--outcome', required=True, choices=OUTCOMES); a.add_argument('--minutes', type=int, required=True)
    for opt in ('controls','audio','graphics','save-reload'): a.add_argument('--'+opt, action='store_true')
    b = s.add_parser('summary'); b.add_argument('ledger', type=Path); b.add_argument('--commit', required=True); b.add_argument('--builder-version', required=True); b.add_argument('--device')
    args = p.parse_args()
    rows = load(args.ledger) if args.ledger.exists() else []
    if not isinstance(rows, list): p.error('Ledger must be a JSON list')
    try:
        if args.cmd == 'record':
            r = record(load(args.report), args.title, args.device, args.os, args.outcome, args.minutes, args.controls, args.audio, args.graphics, args.save_reload)
            rows = merge(rows, r)
            args.ledger.parent.mkdir(parents=True, exist_ok=True)
            tmp = args.ledger.with_suffix(args.ledger.suffix+'.tmp'); tmp.write_text(json.dumps(rows, indent=2)+'\n', encoding='utf-8'); tmp.replace(args.ledger)
            print('Saved tester-reported observation; not independently verified.')
        else:
            print(json.dumps(summarize(rows, args.commit, args.builder_version, args.device), indent=2))
    except (ValueError, KeyError, TypeError, OSError) as e:
        p.error(str(e))

if __name__ == '__main__': main()
