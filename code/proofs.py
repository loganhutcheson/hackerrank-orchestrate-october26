"""Checked observations and the tombstone audit's whole-case proof gate.

Empty collections are observations, not automatic absence proofs. These tools
derive receipts from parser-owned source data; the model cannot declare scope.
"""
from __future__ import annotations
import hashlib
import json
from datetime import datetime
from evidence import present


def timestamp(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')).timestamp() if value else 0


def values(obj):
    if isinstance(obj, dict):
        for item in obj.values():
            yield from values(item)
    elif isinstance(obj, list):
        for item in obj:
            yield from values(item)
    elif isinstance(obj, str):
        yield obj.casefold()


class ProofTools:
    def __init__(self, auditor):
        self.auditor = auditor
        self.receipts = {}
        self.ingested = set()
        self.ledgers = {}
        self.subjects = {}

    def _subject(self, request):
        key = (request['case_id'], request.get('email'), request.get('requested_at'), request['audit_at'])
        if key not in self.subjects:
            self.subjects[key] = self.auditor.identifiers(request)
        return self.subjects[key]

    def _stable_ids(self, request):
        subject=self._subject(request)
        result={identifier for identifier in subject if identifier.startswith('user_')}
        result.update(row['user_id'].casefold() for row in getattr(self.auditor,'identities',[])
            if row['user_id'].casefold() in subject)
        return result

    def _eligible(self, request, observed_at, captured_at):
        try:
            observed, captured, cutoff = map(timestamp, [observed_at, captured_at, request['audit_at']])
            return timestamp(request.get('requested_at', '')) <= observed <= captured <= cutoff
        except (TypeError, ValueError):
            return False

    def _facts(self, request):
        subject = self._subject(request)
        cutoff = timestamp(request['audit_at'])
        candidates = [fact for fact in self.auditor.facts if fact['available'] <= cutoff]
        resources = {(fact['sys'], fact['rid']) for fact in candidates if fact['ids'] & subject}
        for observed, identifiers, linked in self.auditor.links:
            if observed <= cutoff and identifiers & subject:
                resources.update((None, rid) for rid in linked)
        resources.update(self.checked_account_resources(request))
        return [fact for fact in candidates if (fact['sys'],fact['rid']) in resources or (None,fact['rid']) in resources]

    def checked_account_resources(self, request):
        return {(receipt['system_id'],receipt['resource_id']) for receipt in self.receipts.values()
            if receipt['tool']=='check_account_link' and receipt['result']=='PROVEN'
            and receipt['case_id']==request['case_id'] and receipt['audit_at']==request['audit_at']}

    def _linked(self, request, record, system_id, resource_id):
        subject = self._subject(request)
        # A different stable user reference must not be overridden by an email.
        stable = [record.get(key) for key in ('user_id', 'subject_reference', 'customer_reference')]
        explicit = [str(value).casefold() for value in stable if present(value) and str(value).startswith('user_')]
        if explicit and not set(explicit) & subject:
            return False
        strong = {value for value in subject if '@' in value or value.startswith('user_') or len(value) == 64}
        if set(values(record)) & strong:
            return True
        return any(fact['rid'] == resource_id and fact['sys'] == system_id for fact in self._facts(request))

    def known_profile_ids(self, request, system_id='account_service'):
        subject=self._subject(request);cutoff=timestamp(request['audit_at'])
        known={fact['rid'] for fact in self._facts(request) if fact['sys']==system_id and fact['cat']=='USER_PROFILE'}
        known.update(rid for system,rid in self.checked_account_resources(request) if system==system_id)
        for link in getattr(self.auditor,'catalog',[]):
            if link['system']==system_id and link['time']<=cutoff and link['ids']&subject:
                known.add(link['rid'])
        if system_id=='account_service':
            for observed,identifiers,resources in self.auditor.links:
                if observed<=cutoff and identifiers&subject:
                    known.update(resource for resource in resources if resource.rsplit('_',1)[0]=='account')
        return known

    def _receipt(self, request, tool, result='UNKNOWN', **fields):
        receipt = {'tool': tool, 'result': result, 'case_id': request['case_id'],
            'audit_at': request['audit_at'], 'resource_id': None, 'system_id': None,
            'category': None, 'state': None, 'evidence_id': None,
            'observed_at': None, 'captured_at': None, 'source_pointer': None,
            'scope': None, 'observation': {}, 'reasons': [], **fields}
        receipt['proof_id'] = hashlib.sha256(json.dumps(receipt, sort_keys=True).encode()).hexdigest()[:24]
        self.receipts[receipt['proof_id']] = receipt
        return receipt

    def _admit(self, request, receipt, data, copy='primary'):
        if receipt['result'] not in {'PROVEN', 'VIOLATED'} or not receipt['resource_id'] or not receipt['state']:
            return
        key = (receipt['case_id'], receipt['proof_id'], receipt['resource_id'], copy)
        if key in self.ingested:
            return
        self.ingested.add(key)
        self.auditor.add(receipt['resource_id'], receipt['observed_at'], receipt['evidence_id'],
            receipt['state'], {**data, 'checked_proof_id': receipt['proof_id'],
                'checked_subject': sorted(self._subject(request))},
            receipt['system_id'], receipt['category'], receipt['captured_at'], 5, copy=copy,
            allow_unknown=True)

    def check_record(self, request, evidence_id, resource_id):
        matches = [row for row in getattr(self.auditor, 'record_sources', [])
            if row['evidence_id'] == evidence_id and row['record'].get('resource_id') == resource_id]
        eligible = [row for row in matches if self._eligible(request, row['observed_at'], row['captured_at'])]
        if not eligible:
            return self._receipt(request, 'check_record', evidence_id=evidence_id, resource_id=resource_id,
                reasons=['No eligible structured record was captured for this resource'])
        row = max(eligible, key=lambda entry: timestamp(entry['observed_at']))
        record = row['record']; category = row['category']; system_id = row['system_id']
        details = dict(evidence_id=evidence_id, resource_id=resource_id, system_id=system_id,
            category=category, observed_at=row['observed_at'], captured_at=row['captured_at'],
            source_pointer=row.get('source_pointer'), observation={'record': record})
        if not self._linked(request, record, system_id, resource_id):
            return self._receipt(request, 'check_record', **details, reasons=['The record is not linked to this subject'])
        if category == 'ACCOUNT_TOMBSTONE':
            stable = [record.get(key) for key in ('user_id', 'subject_reference', 'customer_reference')]
            subject = self._subject(request)
            stable_ok = any(present(value) and str(value).casefold() in self._stable_ids(request) for value in stable)
            names = {'name', 'full_name', 'display_name'}
            required_groups = [names, {'email'}, {'phone'}, {'email_hash'}]
            missing = [sorted(group) for group in required_groups if not group & record.keys()]
            pii = names | {'email', 'phone', 'email_hash', 'customer_email', 'customer_phone',
                'address', 'postal_address', 'date_of_birth', 'ip_address'}
            exposed = [key for key in pii if present(record.get(key))]
            details['observation'] = {'record': record, 'exposed_fields': sorted(exposed),
                'missing_field_groups': missing, 'stable_reference_preserved': stable_ok}
            if not stable_ok:
                return self._receipt(request, 'check_record', **details, reasons=['The permitted stable subject reference is not established'])
            if str(record.get('account_status', '')).upper() != 'DELETED':
                return self._receipt(request, 'check_record', **details, reasons=['Deleted-account condition is not established'])
            if exposed:
                receipt = self._receipt(request, 'check_record', 'VIOLATED', **details, state='EXPOSED',
                    reasons=['Prohibited direct identifiers remain'])
            elif missing:
                return self._receipt(request, 'check_record', **details, reasons=['The capture omits required identifier fields'])
            else:
                receipt = self._receipt(request, 'check_record', 'PROVEN', **details, state='REDACTED')
        else:
            explicit_absence = record.get('rows') in (0, '0') or str(record.get('status_code')) == '404' or record.get('result') == 'NOT_FOUND'
            state = 'ABSENT' if explicit_absence else self.auditor.infer(resource_id, record)
            action = self.auditor.policy.get(category)
            expected = {'DELETE': 'ABSENT', 'REDACT': 'REDACTED', 'ANONYMIZE': 'ANONYMIZED', 'RETAIN': 'PRESENT'}.get(action)
            if category == 'DATA_FLOW': expected = 'DISABLED'
            if category == 'BACKUP_ARCHIVE': expected = 'BLOCKED'
            if not expected:
                return self._receipt(request, 'check_record', **details, reasons=['No applicable policy action is established'])
            receipt = self._receipt(request, 'check_record', 'PROVEN' if state == expected else 'VIOLATED',
                **details, state=state)
        self._admit(request, receipt, record, row.get('copy', 'primary'))
        return receipt

    def _scope(self, snapshot, request, resource_id):
        scope = snapshot.get('scope')
        complete = snapshot.get('complete') is True
        if snapshot.get('partial') or snapshot.get('truncated') or snapshot.get('has_more'):
            return False, 'Capture is partial or paginated'
        if snapshot.get('filters') or snapshot.get('limit') is not None or snapshot.get('offset'):
            return False, 'Capture has an additional filter or pagination bound'
        total=snapshot.get('total_count')
        if total is not None and (type(total) is not int or total!=len(snapshot['records'])):
            return False, 'Capture row count does not establish complete coverage'
        if not complete or not isinstance(scope, dict):
            return False, 'Capture does not explicitly declare complete coverage and its scope'
        if any(scope.get(key) for key in ('filters','filter','where','predicate','region','limit','offset')):
            return False, 'Declared scope contains additional restrictions'
        kind = scope.get('kind')
        if kind in {'collection', 'table'}:
            if scope.get('system_id', snapshot['system_id']) != snapshot['system_id']:
                return False, 'Declared scope belongs to another system'
            if scope.get('collection', snapshot['collection']) != snapshot['collection']:
                return False, 'Declared scope belongs to another collection'
            return True, None
        if kind == 'subject':
            value = scope.get('subject_reference', scope.get('user_id'))
            if isinstance(value, str) and value.casefold() in self._subject(request):
                return True, None
        if kind == 'resource' and resource_id and scope.get('resource_id') == resource_id:
            return True, None
        return False, 'Declared scope does not establish coverage for this subject/resource'

    def check_profile_absence(self, request, evidence_id, system_id='account_service',
                              collection='customer_profiles', resource_id=None):
        snapshots = [snapshot for snapshot in getattr(self.auditor, 'snapshots', [])
            if snapshot['evidence_id'] == evidence_id and snapshot['system_id'] == system_id
            and snapshot['collection'] == collection]
        eligible = [snapshot for snapshot in snapshots if self._eligible(request, snapshot['observed_at'], snapshot['captured_at'])]
        details = dict(evidence_id=evidence_id, system_id=system_id, category='USER_PROFILE', resource_id=resource_id)
        if not eligible:
            return self._receipt(request, 'check_profile_absence', **details,
                reasons=['No eligible profile snapshot was captured for this system/collection'])
        known = self.known_profile_ids(request,system_id)
        if resource_id and resource_id not in known:
            return self._receipt(request, 'check_profile_absence', **details,
                reasons=['The supplied account resource ID has no grounded subject link'])
        if resource_id is None and len(known) == 1:
            resource_id = next(iter(known))
        snapshot = max(eligible, key=lambda entry: timestamp(entry['observed_at']))
        details.update(resource_id=resource_id, observed_at=snapshot['observed_at'],
            captured_at=snapshot['captured_at'], source_pointer=snapshot.get('source_pointer'),
            scope=snapshot.get('scope'))
        matched = [record for record in snapshot['records'] if self._linked(request, record, system_id, record.get('resource_id'))]
        details['observation'] = {'row_count': len(snapshot['records']), 'matched_count': len(matched),
            'matched_resource_ids': [record.get('resource_id') for record in matched]}
        if matched:
            receipt = self._receipt(request, 'check_profile_absence', 'VIOLATED', **details, state='PRESENT',
                reasons=['The snapshot contains a profile linked to this subject'])
            for record in matched:
                rid = record.get('resource_id')
                if rid:
                    self._admit(request,{**receipt,'resource_id':rid},record,snapshot.get('copy','primary'))
            return receipt
        covered, reason = self._scope(snapshot, request, resource_id)
        reasons = [] if covered else [reason]
        if not resource_id:
            reasons.append('The original account resource ID remains ungrounded')
        if reasons:
            return self._receipt(request, 'check_profile_absence', **details, reasons=reasons)
        receipt = self._receipt(request, 'check_profile_absence', 'PROVEN', **details, state='ABSENT')
        self._admit(request, receipt, {'snapshot_query': details['observation']}, snapshot.get('copy', 'primary'))
        return receipt

    def _current(self, request):
        latest = {}
        for fact in self._facts(request):
            if fact['time'] < timestamp(request.get('requested_at', '')):
                continue
            key = fact['sys'], fact['rid'], fact.get('copy', 'primary')
            if key not in latest or (fact['time'], fact['rank'], fact['eid']) > (latest[key]['time'], latest[key]['rank'], latest[key]['eid']):
                latest[key] = fact
        return list(latest.values())

    def _checked_absence(self, fact):
        proof_id=fact['data'].get('checked_proof_id')
        receipt=self.receipts.get(proof_id,{})
        return (receipt.get('result')=='PROVEN' and receipt.get('state')=='ABSENT'
            and receipt.get('category')=='USER_PROFILE' and receipt.get('resource_id')==fact['rid']
            and receipt.get('evidence_id')==fact['eid']
            and any(key[1:]==(proof_id,fact['rid'],fact.get('copy','primary')) for key in self.ingested))

    def check_coverage(self, request):
        current = self._current(request)
        tombstones = [fact for fact in current if fact['cat'] == 'ACCOUNT_TOMBSTONE']
        if not tombstones:
            return {'applies': False, 'case_id': request['case_id'], 'can_complete': None, 'obligations': []}
        obligations = []
        for fact in current:
            if fact['cat'] == 'USER_PROFILE':
                continue
            if fact['cat'] in {'ACCOUNT_TOMBSTONE', 'SECURITY_AUDIT_LOG', 'LEGAL_HOLD_RECORD'}:
                receipt = self.check_record(request, fact['eid'], fact['rid'])
                result, reasons, proof_ids = receipt['result'], receipt['reasons'], [receipt['proof_id']]
            else:
                expected = {'DELETE': 'ABSENT', 'REDACT': 'REDACTED', 'ANONYMIZE': 'ANONYMIZED', 'RETAIN': 'PRESENT'}.get(self.auditor.policy.get(fact['cat']))
                if fact['cat'] == 'DATA_FLOW': expected = 'DISABLED'
                if fact['cat'] == 'BACKUP_ARCHIVE': expected = 'BLOCKED'
                result = 'PROVEN' if expected and fact['state'] == expected else 'VIOLATED'
                reasons, proof_ids = [], []
            obligations.append({'check': 'record_policy', 'system_id': fact['sys'], 'resource_id': fact['rid'],
                'category': fact['cat'], 'copy': fact.get('copy', 'primary'), 'result': result,
                'proof_ids': proof_ids, 'reasons': reasons})
        profiles = [fact for fact in self._current(request) if fact['cat'] == 'USER_PROFILE']
        profile_proofs = []
        for fact in profiles:
            record = fact['data']
            if fact['state'] == 'ABSENT' and (record.get('rows') in (0, '0') or record.get('status_code') in (404, '404') or record.get('http_status') in (404, '404') or record.get('result') == 'NOT_FOUND' or self._checked_absence(fact)):
                receipt = self._receipt(request, 'check_profile_absence', 'PROVEN', resource_id=fact['rid'],
                    system_id=fact['sys'], category='USER_PROFILE', state='ABSENT', evidence_id=fact['eid'],
                    observed_at=datetime.fromtimestamp(fact['time'], datetime.fromisoformat(request['audit_at'].replace('Z','+00:00')).tzinfo).isoformat(),
                    captured_at=datetime.fromtimestamp(fact['available'], datetime.fromisoformat(request['audit_at'].replace('Z','+00:00')).tzinfo).isoformat(),
                    scope={'kind':'resource','resource_id':fact['rid']}, observation={'lookup':record})
                profile_proofs.append(receipt)
            elif fact['state'] in {'PRESENT', 'EXPOSED'}:
                profile_proofs.append(self._receipt(request, 'check_profile_absence', 'VIOLATED',
                    resource_id=fact['rid'], system_id=fact['sys'], category='USER_PROFILE', state='PRESENT',
                    evidence_id=fact['eid'], reasons=['A linked profile remains present']))
            else:
                profile_proofs.append(self._receipt(request, 'check_profile_absence',
                    resource_id=fact['rid'], system_id=fact['sys'], category='USER_PROFILE',
                    evidence_id=fact['eid'], reasons=['This profile copy lacks a checked absence observation']))
        # Inspect actual collection captures, including empty arrays, even when no
        # profile row was emitted by the record parser.
        candidate_sources = {fact['eid'] for fact in tombstones}
        if not profile_proofs:
            known_profiles=self.known_profile_ids(request)
            for snapshot in getattr(self.auditor, 'snapshots', []):
                if snapshot['evidence_id'] in candidate_sources and snapshot['system_id'] == 'account_service' and snapshot['collection'] == 'customer_profiles':
                    for resource_id in sorted(known_profiles) if known_profiles else [None]:
                        profile_proofs.append(self.check_profile_absence(request, snapshot['evidence_id'],resource_id=resource_id))
        if not profile_proofs:
            profile_proofs = [self._receipt(request, 'check_profile_absence',
                system_id='account_service', category='USER_PROFILE', reasons=['Original-profile absence proof is missing'])]
        overall = 'VIOLATED' if any(proof['result'] == 'VIOLATED' for proof in profile_proofs) else 'PROVEN' if all(proof['result'] == 'PROVEN' for proof in profile_proofs) else 'UNKNOWN'
        obligations.insert(0, {'check':'original_profile_absence', 'system_id':'account_service',
            'category':'USER_PROFILE', 'resource_id':profile_proofs[0].get('resource_id'), 'result':overall,
            'proof_ids':[proof['proof_id'] for proof in profile_proofs],
            'reasons':sorted({reason for proof in profile_proofs for reason in proof['reasons']})})
        observed_copies={(fact['sys'],fact['rid'],fact.get('copy','primary')) for fact in self._current(request)}
        old_replicas={}
        for fact in self._facts(request):
            key=(fact['sys'],fact['rid'],fact.get('copy','primary'))
            if fact.get('copy','primary')!='primary' and key not in observed_copies and fact['time']<timestamp(request.get('requested_at','')):
                if key not in old_replicas or fact['time']>old_replicas[key]['time']:old_replicas[key]=fact
        for fact in old_replicas.values():
            if fact['state'] in {'PRESENT','EXPOSED','ACTIVE'} and self.auditor.policy.get(fact['cat'])!='RETAIN':
                obligations.append({'check':'replica_treatment','system_id':fact['sys'],'resource_id':fact['rid'],
                    'category':fact['cat'],'copy':fact.get('copy'),'result':'UNKNOWN','proof_ids':[],
                    'reasons':['A previously observed replica lacks post-request treatment proof']})
        ledger = {'applies': True, 'case_id': request['case_id'], 'can_complete': all(item['result'] == 'PROVEN' for item in obligations),
            'obligations': obligations}
        self.ledgers[request['case_id']] = ledger
        return ledger
