"""Validate agent-proposed identity paths without asserting record state."""
from __future__ import annotations

import json
import re
from main import IDENT, stamp
from evidence import present

# Field roles are deliberately explicit. Unknown semantics need another source,
# not an agent assertion that arbitrary co-occurring strings are related.
IDENTITY_FIELDS = {'user_id', 'subject_reference', 'customer_reference', 'email',
    'customer_email', 'owner_email', 'contact_address', 'lookup_key', 'email_hash'}
BRIDGE_FIELDS = {'customer_key', 'legacy_customer_key', 'subject_key', 'identity_key'}
ACCOUNT_FIELDS = {'account_id', 'profile_id', 'resource_id', 'entity_key'}
TIME_FIELDS = {'captured_at', 'observed_at', 'recorded_at', 'event_time', 'exported_at'}


def record_at(source, pointer):
    """Return one JSON/CSV row and enclosing timestamps, never a joined excerpt."""
    if source.get('suffix') not in {'.json', '.csv'}:
        raise ValueError('Link checking supports JSON records and indexed CSV rows; seek a structured mapping')
    if not isinstance(pointer, str) or (pointer and not pointer.startswith('/')):
        raise ValueError('source_pointer must be a JSON pointer, or an empty string for a CSV row/root object')
    obj = json.loads(source['text'])
    times = []
    def collect(value):
        if isinstance(value, dict):
            times.extend(value[key] for key in TIME_FIELDS if value.get(key))
    collect(obj)
    for token in pointer.split('/')[1:] if pointer else []:
        token = token.replace('~1', '/').replace('~0', '~')
        if isinstance(obj, list):
            if not token.isdigit(): raise ValueError('Invalid array index in source_pointer')
            obj = obj[int(token)]
        elif isinstance(obj, dict):
            obj = obj[token]
        else:
            raise ValueError('source_pointer traverses a scalar')
        collect(obj)
    if not isinstance(obj, dict) or any(isinstance(v, (list, dict)) for v in obj.values()):
        raise ValueError('Select one flat mapping record, not a bundle or neighboring rows')
    return obj, times


def conflicting_owner(index, references, stable, cutoff):
    """Look beyond the selected edges for an explicit competing stable owner."""
    # Cache structural locations only; eligibility remains request-specific.
    if not hasattr(index, '_link_records'):
        index._link_records = []
        def walk(value, pointer, source_id):
            if isinstance(value, dict):
                if not any(isinstance(v, (dict, list)) for v in value.values()):
                    index._link_records.append((source_id, pointer))
                for key, item in value.items():
                    walk(item, pointer+'/'+key.replace('~','~0').replace('/','~1'), source_id)
            elif isinstance(value, list):
                for number, item in enumerate(value):walk(item, pointer+'/'+str(number), source_id)
        for source_id, source in index.sources.items():
            if source.get('suffix') in {'.json', '.csv'}:
                try:walk(json.loads(source['text']), '', source_id)
                except ValueError:continue
    for source_id, pointer in index._link_records:
        source = index.sources[source_id]
        try:
            captured = stamp(source['captured_at'])
            if not captured or captured > cutoff:continue
            row, times = record_at(source, pointer)
            if any(stamp(value) > captured for value in times):continue
        except (KeyError, TypeError, ValueError):continue
        if not any(isinstance(row.get(field),str) and row[field] in references for field in BRIDGE_FIELDS | ACCOUNT_FIELDS):
            continue
        owners = {row[field].casefold() for field in ('user_id','subject_reference','customer_reference')
            if isinstance(row.get(field),str) and row[field].startswith('user_')}
        if source.get('kind')=='activity' and row.get('event_type')=='LINK_RESOURCE_IDENTITY':
            owners.update(value for value in IDENT.findall(row.get('details','').lower()) if value.startswith('user_'))
        if owners - stable:
            return {'evidence_id':source_id,'source_pointer':pointer,'conflicting_subjects':sorted(owners-stable)}
    return None


def check_account_link(auditor, index, request, chain):
    """Validate up to four explicit joins and admit only the resulting relation."""
    proof = auditor.proof_tools
    subject = proof._subject(request)
    stable = proof._stable_ids(request)
    strong = {value for value in subject if '@' in value or value in stable or re.fullmatch(r'[a-f0-9]{64}', value)}
    details = dict(system_id='account_service', category='USER_PROFILE', relationship_only=True, chain=[])
    def finish(result='UNKNOWN', reason=None, **extra):
        return proof._receipt(request, 'check_account_link', result, **{**details, **extra},
            reasons=[reason] if reason else [])
    if not isinstance(chain, list) or not 1 <= len(chain) <= 4:
        return finish(reason='Supply one to four cited mapping edges')
    previous = None
    captured_times = []
    for edge in chain:
        if not isinstance(edge, dict) or set(edge) != {'evidence_id', 'source_pointer', 'from_field', 'to_field'}:
            return finish(reason='Each edge needs evidence_id, source_pointer, from_field and to_field')
        if any(not isinstance(value, str) for value in edge.values()):
            return finish(reason='Edge fields must be strings')
        source = index.sources.get(edge['evidence_id'])
        if source is None:
            return finish(reason='Unknown source ID')
        try:
            captured = stamp(source['captured_at'])
            if not captured or captured > stamp(request['audit_at']):
                return finish(reason='Source is unavailable at the audit cutoff')
            record, times = record_at(source, edge['source_pointer'])
            observed = max([stamp(value) for value in times] or [captured])
            if observed > captured:
                return finish(reason='Mapping observation is later than its capture')
            captured_times.append(source['captured_at'])
            start, end = edge['from_field'], edge['to_field']
            if start == end or end not in BRIDGE_FIELDS | ACCOUNT_FIELDS:
                return finish(reason='Unsupported relationship field roles')
            if start == 'details' and source.get('kind') == 'activity':
                if record.get('event_type') != 'LINK_RESOURCE_IDENTITY':
                    return finish(reason='Free-text activity is not an explicit identity mapping')
                identifiers = set(IDENT.findall(record.get('details', '').lower()))
                candidates = identifiers & strong
                if not candidates:
                    return finish(reason='Activity mapping has no grounded subject identifier')
                from_value = sorted(candidates)[0]
                explicit = {value for value in identifiers if value.startswith('user_')}
            else:
                if start not in IDENTITY_FIELDS | BRIDGE_FIELDS | ACCOUNT_FIELDS:
                    return finish(reason='Unsupported identity field role')
                from_value = record.get(start)
                explicit = {str(record[key]).casefold() for key in ('user_id', 'subject_reference', 'customer_reference')
                    if isinstance(record.get(key), str) and record[key].startswith('user_')}
            if explicit - stable:
                return finish('CONFLICT', 'Mapping explicitly names a different stable subject')
            to_value = record.get(end)
            if not isinstance(from_value, str) or not isinstance(to_value, str) or not present(from_value) or not present(to_value) or len(to_value) > 180:
                return finish(reason='Both selected fields must contain nonempty literal identifiers')
            if previous is None:
                if from_value.casefold() not in strong:
                    return finish(reason='The first edge does not start at a resolved subject identifier')
            elif from_value != previous:
                return finish(reason='The next edge does not join the exact preceding reference')
            details['chain'].append({**edge, 'from_value': from_value, 'to_value': to_value,
                'observed_at': max(times, key=stamp) if times else source['captured_at'],
                'captured_at': source['captured_at']})
            previous = to_value
        except (KeyError, IndexError, TypeError, ValueError):
            return finish(reason='The source pointer, record, or timestamp is invalid')
    if chain[-1]['to_field'] not in ACCOUNT_FIELDS:
        return finish(reason='The chain does not end at an account resource field')
    systems = {record[key] for key in ('system_id', 'system', 'data_store', 'target_system', 'component') if record.get(key)}
    if systems and systems != {'account_service'}:
        return finish('CONFLICT', 'The final mapping identifies a different system')
    if not systems and not re.fullmatch(r'account_\d+', previous):
        return finish(reason='A nonstandard account ID needs an explicit account_service mapping')
    conflict = conflicting_owner(index, {edge['to_value'] for edge in details['chain']}, stable, stamp(request['audit_at']))
    if conflict:
        return finish('CONFLICT', 'Another eligible record assigns a chain reference to a different stable subject',
            conflicting_source=conflict)
    receipt = finish('PROVEN', resource_id=previous, evidence_id=chain[-1]['evidence_id'],
        source_pointer=chain[-1]['source_pointer'], captured_at=max(captured_times, key=stamp),
        observed_at=max((edge['observed_at'] for edge in details['chain']), key=stamp),
        observation={'relationship': 'subject_to_account', 'state_not_inferred': True})
    # The receipt registers a case- and system-scoped relationship. Do not add
    # a global bare-ID alias that could pull another system's same-named record
    # (or another request's mapping) into this audit.
    return receipt
