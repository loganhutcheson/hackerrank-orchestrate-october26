"""Run after closing Codex/OpenCode to export this project's session traces."""
from pathlib import Path
import argparse
import json
import os
import re
import shutil
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parent
SENSITIVE = {'api_key', 'apikey', 'access_token', 'refresh_token', 'password',
             'authorization', 'private_key', 'client_secret', 'cookie', 'cookies'}


def redact(value):
    if isinstance(value, dict):
        if value.get('role') in {'system', 'developer'} or value.get('type') in {'reasoning', 'agent_reasoning'}:
            return {'type': value.get('type', 'message'), 'redacted': 'Private instructions or internal reasoning'}
        return {key: '[REDACTED]' if key.lower() in SENSITIVE else redact(item)
                for key, item in value.items()}
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, str):
        value = value.replace(str(Path.home()), '[HOME]')
        value = re.sub(r'\bsk-[A-Za-z0-9_-]{20,}\b', '[REDACTED]', value)
        value = re.sub(r'(?i)\bBearer\s+[A-Za-z0-9._~+/-]{16,}', 'Bearer [REDACTED]', value)
        value = re.sub(r'-----BEGIN [^-]*PRIVATE KEY-----.*?-----END [^-]*PRIVATE KEY-----',
                       '[REDACTED PRIVATE KEY]', value, flags=re.S)
    return value


def sources():
    base = Path(os.environ.get('CODEX_HOME', str(Path.home()/'.codex')))/'sessions'
    codex = []
    for path in sorted(base.rglob('rollout-*.jsonl')):
        with path.open(encoding='utf-8') as stream:
            for line in stream:
                try: entry = json.loads(line)
                except ValueError: continue
                if entry.get('type') in {'session_meta', 'turn_context'}:
                    cwd = entry.get('payload', {}).get('cwd')
                    if cwd and Path(cwd).resolve() == ROOT:
                        codex.append(path)
                        break
    cli = shutil.which('opencode')
    if not cli and (Path.home()/'.local/bin/opencode').exists():
        cli = str(Path.home()/'.local/bin/opencode')
    sessions = []
    if cli:
        result = subprocess.run([cli, 'session', 'list', '--format', 'json'],
                                capture_output=True, text=True, check=True, timeout=30)
        sessions = [row for row in json.loads(result.stdout)
                    if Path(row.get('directory', '')).resolve() == ROOT]
    return codex, cli, sessions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Inventory only; do not copy active traces')
    args = parser.parse_args()
    codex, cli, sessions = sources()
    if not codex:
        raise SystemExit('No Codex traces found for this project; check CODEX_HOME.')
    print(f'Project traces: {len(codex)} Codex session(s), {len(sessions)} OpenCode session(s).')
    if args.check:
        print('Inventory only. Close Codex/OpenCode, then run this script without --check.')
        return
    stage = ROOT/'submission'/'agent-trace'
    files = []
    for source in codex:
        target = stage/'codex'/source.name
        target.parent.mkdir(parents=True, exist_ok=True)
        with source.open(encoding='utf-8') as incoming, target.open('w', encoding='utf-8') as outgoing:
            for number, line in enumerate(incoming, 1):
                try: entry = json.loads(line)
                except ValueError:
                    raise SystemExit(f'Incomplete trace line {number}; close the app before exporting.')
                kind = entry.get('type')
                if kind in {'compacted', 'retained_context'}:
                    entry['payload'] = {'redacted': 'Internal context'}
                elif kind in {'world_state', 'turn_context', 'session_meta'}:
                    safe = {'id', 'timestamp', 'cwd', 'originator', 'cli_version', 'source',
                            'model_provider', 'model', 'git', 'turn_id', 'reasoning_effort'}
                    entry['payload'] = {key:value for key,value in entry.get('payload',{}).items() if key in safe}
                outgoing.write(json.dumps(redact(entry), ensure_ascii=False)+'\n')
        files.append(target)
    for session in sessions:
        result = subprocess.run([cli, 'export', session['id'], '--sanitize'],
                                capture_output=True, text=True, check=True, timeout=60)
        target = stage/'opencode'/(session['id']+'.json')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(redact(json.loads(result.stdout)), ensure_ascii=False, indent=2)+'\n')
        files.append(target)
    target = stage/'chat_transcript.txt'
    target.write_text(redact((ROOT/'log.txt').read_text(encoding='utf-8')), encoding='utf-8')
    files.append(target)
    archive = ROOT/'submission'/'agent-trace.zip'
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as output:
        for path in files:
            output.write(path, str(path.relative_to(stage.parent)))
    print(f'Created {archive.name} with {len(files)} reviewed-source exports.')
    print('Review submission/agent-trace/ for private information before uploading; automatic redaction is limited.')


if __name__ == '__main__':
    main()
