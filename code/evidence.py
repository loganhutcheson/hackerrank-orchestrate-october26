"""Normalize participant log formats without interpreting workflow claims as facts."""
from __future__ import annotations
import json
import re

PAIRS = re.compile(r'(\w+)=(?:"((?:\\.|[^"\\])*)"|(\S+))')


def key_values(text):
    result = {}
    for key, quoted, bare in PAIRS.findall(text):
        if quoted:
            try:
                result[key] = json.loads('"' + quoted + '"')
            except ValueError:
                result[key] = quoted
        else:
            result[key] = bare
    return result


def log_events(text):
    """Yield timestamp, service, trace, event and fields for each event line."""
    for number, line in enumerate(text.splitlines()):
        if not line.strip():
            continue
        timestamp = line.split()[0]
        if not re.match(r'\d{4}-\d\d-\d\dT', timestamp):
            continue
        bracket = re.match(r'\S+ \[\w+\] \[([^]]+)\] \[([^]]+)\] ([a-z_]+): (.*)', line)
        pipe = [part.strip() for part in line.split('|')]
        if bracket:
            service, trace, event = bracket[1], bracket[2], bracket[3]
            fields = key_values(bracket[4])
        elif len(pipe) >= 6 and pipe[1] in {'DEBUG', 'INFO', 'WARN', 'ERROR'}:
            _, _, service, trace, event = pipe[:5]
            fields = key_values('|'.join(pipe[5:]))
        elif line[len(timestamp):].lstrip().startswith('{'):
            try:
                fields = json.loads(line[len(timestamp):].strip())
            except ValueError:
                continue
            service = fields.get('service', fields.get('logger', ''))
            trace = fields.get('trace_id', '')
            event = fields.get('event', '')
        else:
            fields = key_values(line)
            if 'message' in fields:
                fields.update(key_values(fields['message']))
            syslog = re.match(r'\S+ <\d+>\d+ \S+ (\S+) (\S+)', line)
            service = fields.get('system', fields.get('service', fields.get('function', syslog[1] if syslog else '')))
            trace = fields.get('trace_id', fields.get('requestId', syslog[2] if syslog else ''))
            event = fields.get('event', '')
        if event:
            yield timestamp, service, trace or f'single-line-{number}', event, fields


def present(value):
    return value is not None and str(value).strip().lower() not in {'', 'null', 'none', '[redacted]', 'redacted'}


def enabled(value):
    if value in (False, 0) or str(value).lower() in {'false', '0', 'disabled', 'deny', 'blocked'}:
        return False
    if value in (True, 1) or str(value).lower() in {'true', '1', 'enabled', 'allow', 'active'}:
        return True
    return None


def phone_token(value):
    if not isinstance(value, str) or not re.fullmatch(r'\+?[\d\s().-]+', value):
        return None
    digits = re.sub(r'\D', '', value)
    return 'phone:' + digits if 8 <= len(digits) <= 15 else None
