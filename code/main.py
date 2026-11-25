"""Evidence-grounded deletion audit. Uses only participant-facing dataset files."""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import re
import sqlite3
import subprocess
import time
import urllib.request
from collections import defaultdict, Counter
from datetime import datetime
from pathlib import Path
from evidence import log_events, present, enabled, phone_token

ROOT = Path(__file__).resolve().parents[1]
MODEL = 'muse-glimmer:30b-mlx'
RESOURCE = re.compile(r'\b(?:account|search|support|analytics|backup|data_flow|audit_record|legal_hold|export|tombstone|email_delivery|marketing|cache|telemetry|object)_[0-9]+\b')
IDENT = re.compile(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|\buser_\d+\b|\b[a-f0-9]{64}\b', re.I)
SYS = {'account':'account_service','search':'search_service','support':'support_platform','analytics':'analytics_platform','backup':'backup_service','data_flow':'integration_service','audit_record':'security_service','legal_hold':'legal_service','export':'export_service','tombstone':'identity_service','email_delivery':'email_delivery_service','marketing':'marketing_platform','cache':'cache_service','telemetry':'telemetry_service','object':'object_storage'}
CAT = {'account':'USER_PROFILE','search':'SEARCH_INDEX_ENTRY','support':'SUPPORT_MESSAGE','analytics':'ANALYTICS_PROFILE','backup':'BACKUP_ARCHIVE','data_flow':'DATA_FLOW','audit_record':'SECURITY_AUDIT_LOG','legal_hold':'LEGAL_HOLD_RECORD','export':'USER_EXPORT','tombstone':'ACCOUNT_TOMBSTONE','email_delivery':'EMAIL_DELIVERY_LOG','marketing':'MARKETING_PROFILE','cache':'CACHE_ENTRY','telemetry':'PRODUCT_TELEMETRY','object':'SUPPORT_ATTACHMENT'}
PHASES = ['FINDING','REMEDIATION','VERIFICATION']
OPS = ['REPORT_REMAINING_RECORD','REPORT_EXPOSED_PII','REPORT_ACTIVE_DATA_FLOW','REPORT_RESTORE_RISK','DISABLE_DATA_FLOW','BLOCK_RESTORE','DELETE_RECORD','REDACT_RECORD','ANONYMIZE_RECORD','VERIFY_RECORD_ABSENT','VERIFY_RECORD_PRESENT','VERIFY_RECORD_REDACTED','VERIFY_RECORD_ANONYMIZED','VERIFY_DATA_FLOW_DISABLED','VERIFY_RESTORE_BLOCKED']
STATES = dict(zip(OPS,['PRESENT','PRESENT','ACTIVE','ACTIVE','DISABLED','BLOCKED','ABSENT','REDACTED','ANONYMIZED','ABSENT','PRESENT','REDACTED','ANONYMIZED','DISABLED','BLOCKED']))

def stamp(value):
    return datetime.fromisoformat(value.replace('Z','+00:00')).timestamp() if value else 0

def rows(name):
    with (ROOT/'dataset'/name).open(newline='',encoding='utf-8') as f:return list(csv.DictReader(f))

def prefix(rid):return rid.rsplit('_',1)[0]

def strings(obj):
    if isinstance(obj,dict):
        for v in obj.values():yield from strings(v)
    elif isinstance(obj,list):
        for v in obj:yield from strings(v)
    elif isinstance(obj,str):yield obj

class Auditor:
    def __init__(self,cache_only=False):
        self.facts=[];self.links=[];self.warnings=[]
        self.cache_only=cache_only;self.catalog=[];self.coverage=[];self.unresolved=[];self.agent_unresolved={}
        self.snapshots=[];self.record_sources=[]
        self.policy={r['data_category']:r['required_action'] for r in rows('deletion_rules.csv')}
        self.identities=rows('user_identities.csv');self.history=rows('user_audit_log.csv')
        self.name_counts=Counter(user['name'].casefold() for user in self.identities)
        self.activity=rows('system_activity.csv')
        for event in self.activity:
            if event['event_type']=='LINK_RESOURCE_IDENTITY':
                alias=re.search(r'\(([^)]+)\)',event['details'])
                self.catalog.append({'rid':event['resource_id'],'alias':alias[1] if alias else '',
                    'system':event['target_system'],'time':stamp(event['event_time']),
                    'ids':set(IDENT.findall(event['details'].lower())),'eid':event['activity_id']})
        self.manifest=rows('evidence_files.csv')
        for item in self.manifest:
            self.extract(item)
        for a in self.activity:
            ids=set(IDENT.findall(a['details'].lower()))
            # Operational results establish relationships, never successful deletion.
            if ids:self.links.append((stamp(a['event_time']),ids,{a['resource_id']}))
        self.by_resource=defaultdict(list)
        for f in self.facts:self.by_resource[f['rid']].append(f)
        from proofs import ProofTools
        self.proof_tools=ProofTools(self)

    def add(self,rid,when,eid,state=None,data=None,system=None,category=None,available=None,rank=1,copy='primary',allow_unknown=False):
        if not rid or (not RESOURCE.fullmatch(rid) and not (allow_unknown and system and category and len(rid)<=180)):return
        data=data or {};text=' '.join(strings(data)).lower()
        ids=set(x.lower() for x in IDENT.findall(text))
        ids.update(s.lower() for s in strings(data) if len(s)>=5)
        ids.update(token for value in strings(data) if (token:=phone_token(value)))
        p=prefix(rid)
        self.facts.append(dict(rid=rid,time=stamp(when),available=max(stamp(when),stamp(available or when)),eid=eid,
            state=state,data=data,ids=ids,sys=system or SYS.get(p,'unknown'),cat=category or CAT.get(p,'USER_PROFILE'),rank=rank,copy=copy))

    def infer(self,rid,data):
        p=prefix(rid)
        if 'result' in data and data['result'] in ['FOUND','NOT_FOUND','IDENTIFIABLE','ANONYMIZED','REDACTED','ACTIVE','DISABLED','BLOCKED']:
            return {'FOUND':'PRESENT','NOT_FOUND':'ABSENT','IDENTIFIABLE':'EXPOSED'}.get(data['result'],data['result'])
        if p=='account':return 'ABSENT' if data.get('status_code')==404 or data.get('rows') in [0,'0'] else 'PRESENT'
        if p=='search':return 'ABSENT' if data.get('hits',{}).get('total')==0 else 'PRESENT'
        if p=='data_flow':return 'DISABLED' if enabled(data.get('enabled')) is False else 'ACTIVE'
        if p=='backup':return 'BLOCKED' if enabled(data.get('restore_allowed')) is False else 'ACTIVE'
        if p in ['audit_record','legal_hold']:return 'PRESENT'
        if p in ['analytics','telemetry','support','tombstone','email_delivery']:
            direct=[]
            for k,v in data.items():
                if k in ['email','phone','email_hash','full_name','name','display_name','requester_name','requester_email','requester_phone','customer_email','owner_email','owner_phone'] and v and str(v).lower() not in ['null','none','[redacted]','redacted']:direct.append(v)
            if p in ['analytics','telemetry']:
                direct += [data.get(k) for k in ['user_id','customer_reference','subject_reference'] if present(data.get(k))]
            for k in ['message_text','message_excerpt','body','content']:
                if data.get(k) and re.search(r'[\w.+-]+@[\w.-]+',str(data[k])):direct.append(data[k])
            for k in ['document','profile']:
                if isinstance(data.get(k),dict):
                    if self.infer(rid,data[k])=='EXPOSED':direct.append('nested')
            return 'EXPOSED' if direct else ('ANONYMIZED' if p in ['analytics','telemetry'] else 'REDACTED')
        return 'PRESENT'

    def extract(self,item):
        path=ROOT/'dataset'/item['file_path'];eid=item['file_id'];cap=item['captured_at']
        try:
            if path.suffix=='.json':
                d=json.loads(path.read_text())
                def walk(obj,when=cap,system=None,collection='',pointer=''):
                    if isinstance(obj,list):
                        for index,x in enumerate(obj):walk(x,when,system,collection,pointer+'/'+str(index))
                    elif isinstance(obj,dict):
                        when=obj.get('recorded_at',obj.get('observed_at',obj.get('captured_at',when)))
                        system=obj.get('data_store',obj.get('system',obj.get('origin_system',system)))
                        collection=obj.get('collection',collection)
                        if isinstance(obj.get('records'),list) and system and collection:
                            self.snapshots.append({'evidence_id':eid,'system_id':system,'collection':collection,
                                'observed_at':when,'captured_at':cap,'records':obj['records'],
                                'source_pointer':pointer+'/records','scope':obj.get('scope'),
                                'complete':obj.get('complete',obj.get('is_complete')),
                                'partial':obj.get('partial',False),'truncated':obj.get('truncated',False),
                                'has_more':obj.get('has_more',False),'filters':obj.get('filters',obj.get('filter')),
                                'limit':obj.get('limit'),'offset':obj.get('offset'),
                                'total_count':obj.get('total_count'),'copy':obj.get('copy','primary')})
                        if obj.get('resource_id'):
                            rec=obj
                            if 'record_json' in obj:rec=json.loads(obj['record_json'])
                            cat=obj.get('record_type')
                            if 'attachment' in collection:cat='SUPPORT_ATTACHMENT'
                            self.add(obj['resource_id'],when,eid,self.infer(obj['resource_id'],rec),rec,system,cat,cap,2)
                            resource_prefix=prefix(obj['resource_id'])
                            self.record_sources.append({'evidence_id':eid,'record':rec,'observed_at':when,
                                'captured_at':cap,'source_pointer':pointer,'system_id':system or SYS.get(resource_prefix,'unknown'),
                                'category':cat or CAT.get(resource_prefix),'copy':'primary'})
                        for k,v in obj.items():
                            if isinstance(v,(list,dict)):
                                walk(v,when,k if k in SYS.values() else system,k if k not in ['records','snapshots'] else collection,pointer+'/'+k.replace('~','~0').replace('/','~1'))
                walk(d)
            elif path.suffix=='.sql':
                conn=sqlite3.connect(':memory:');conn.row_factory=sqlite3.Row;conn.executescript(path.read_text())
                for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'"):
                    table=row[0]
                    if table=='snapshot_scope':continue
                    table_rows=[dict(raw) for raw in conn.execute('SELECT * FROM "'+table+'"')]
                    if table.startswith('customer_profiles'):
                        self.snapshots.append({'evidence_id':eid,'system_id':'account_service','collection':'customer_profiles',
                            'observed_at':cap,'captured_at':cap,'records':table_rows,'source_pointer':'table:'+table,
                            'scope':{'kind':'table','table':table,'system_id':'account_service','collection':'customer_profiles'},
                            'complete':True,'copy':table if 'replica' in table else 'primary'})
                    for rec in table_rows:
                        rid=rec.get('resource_id')
                        if not rid:continue
                        system=rec.get('origin_system');category=None
                        if 'record_json' in rec:rec={**json.loads(rec['record_json']),**{k:v for k,v in rec.items() if k!='record_json'}}
                        if 'attachment' in table:category='SUPPORT_ATTACHMENT'
                        copy=table if 'replica' in table else 'primary'
                        self.add(rid,cap,eid,self.infer(rid,rec),rec,system,category,cap,3,copy)
                        self.record_sources.append({'evidence_id':eid,'record':rec,'observed_at':cap,
                            'captured_at':cap,'source_pointer':'table:'+table+'/resource:'+rid,
                            'system_id':system or SYS.get(prefix(rid),'unknown'),
                            'category':category or CAT.get(prefix(rid)),'copy':copy})
                conn.close()
            else:
                if path.suffix in ['.pdf','.png']:
                    digest=hashlib.sha256(path.read_bytes()).hexdigest()[:16]
                    cache=ROOT/'.cache'/(eid+'-'+digest+'.txt')
                    if not cache.exists():
                        cache.parent.mkdir(exist_ok=True)
                        if path.suffix=='.pdf':
                            import pymupdf
                            with pymupdf.open(path) as doc:txt='\n'.join(page.get_text() for page in doc)
                        else:txt=subprocess.check_output(['tesseract',str(path),'stdout'],text=True,stderr=subprocess.DEVNULL)
                        cache.write_text(txt)
                    text=cache.read_text()
                else:text=path.read_text()
                self.text_facts(text,eid,cap,path.suffix,path)
        except Exception as e:self.warnings.append(f'{eid}: {type(e).__name__}: {e}')

    def text_facts(self,text,eid,cap,suffix,path=None):
        traces=defaultdict(list)
        for when,service,trace,event,fields in log_events(text):
            if event == 'record_lookup' and fields.get('resource_id'):
                rid=fields['resource_id']
                self.add(rid,when,eid,self.infer(rid,fields),fields,service,
                         fields.get('record_type'),cap,2)
            else:
                traces[trace].append((when,service,event,fields))
        for line in text.splitlines():
            parts=[x.strip() for x in line.split('|')]
            if len(parts)>=6 and RESOURCE.fullmatch(parts[2]):
                self.add(parts[2],parts[0].lstrip('- '),eid,
                         {'FOUND':'PRESENT','NOT_FOUND':'ABSENT','IDENTIFIABLE':'EXPOSED'}.get(parts[4],parts[4]),
                         {'subject_reference':parts[5]},parts[1],parts[3],cap,2)
        for events in traces.values():
            merged={}
            for _,_,_,kv in events:merged.update(kv)
            ids=set(IDENT.findall(' '.join(merged.values()).lower()))
            rids=set(RESOURCE.findall(' '.join(merged.values())))
            if ids and rids:self.links.append((max(stamp(cap),max(stamp(x[0]) for x in events)),ids,rids))
            cumulative={}
            for when,system,event,kv in sorted(events,key=lambda x:stamp(x[0])):
                cumulative.update(kv)
                rid=kv.get('resource_id')
                if not rid:continue
                state=None
                if event=='profile_lookup_completed':state='ABSENT' if kv.get('rows')=='0' else 'PRESENT'
                elif event=='index_query_completed':state='ABSENT' if kv.get('result')=='miss' else 'PRESENT'
                elif event in ['connector_config_loaded','connector_heartbeat','connector_config_read_completed']:state='DISABLED' if kv.get('enabled')=='false' else 'ACTIVE'
                elif event=='restore_authorization_completed':state='BLOCKED' if kv.get('decision')=='deny' else 'ACTIVE'
                elif event=='restore_policy_read_completed':state='BLOCKED' if kv.get('restore_allowed')=='false' else 'ACTIVE'
                elif event=='restore_candidate_evaluated':state='BLOCKED' if kv.get('deletion_block')=='true' else 'ACTIVE'
                elif event=='audit_record_read_completed':state='PRESENT' if kv.get('rows')=='1' else 'ABSENT'
                elif event in ['analytics_profile_read','analytics_profile_read_completed']:state='ANONYMIZED' if kv.get('direct_identifiers')=='0' or (kv.get('email')=='null' and kv.get('customer_reference','null')=='null') else 'EXPOSED'
                elif event in ['contact_lookup_completed','contact_query_completed']:state='PRESENT' if kv.get('rows')!='0' else 'ABSENT'
                elif event=='analytics_identity_scan':state='EXPOSED'
                elif event=='message_pii_scan':state='EXPOSED'
                elif event=='attachment_pii_scan':state='PRESENT'
                elif event in ['message_read_completed','support_record_read_completed']:state=self.infer(rid,kv)
                elif event in ['tombstone_read_completed','account_tombstone_read_completed']:state=self.infer(rid,kv)
                elif event=='message_read':state='REDACTED' if '[REDACTED]' in kv.get('message_text','') else self.infer(rid,kv)
                elif event=='support_ticket_read_completed':state=self.infer(rid,kv)
                elif event=='export_metadata_read_completed':state='PRESENT'
                elif event=='export_download_check_completed':state='PRESENT' if kv.get('available')=='true' else 'ABSENT'
                if state:
                    category='SUPPORT_ATTACHMENT' if event=='attachment_pii_scan' else None
                    if event in ['contact_lookup_completed','contact_query_completed']:
                        category='SECONDARY_IDENTIFIER'
                    if system=='support_replica':system='support_platform'
                    self.add(rid,when,eid,state,dict(cumulative),system,category=category,available=cap,rank=2)
        if suffix in ['.pdf','.png']:
            from documents import extract_document
            records=extract_document(path,text,self.cache_only)
            for record in records:
                rid=record['resource_id']
                if not RESOURCE.fullmatch(rid):
                    candidates=set(RESOURCE.findall(' '.join([rid,*record['identifiers']])))
                    candidates={candidate for candidate in candidates if CAT.get(prefix(candidate))==record['category']}
                    if len(candidates)!=1:continue
                    rid=next(iter(candidates))
                # The model may describe table row numbers as IDs. Require the
                # literal ID in the source OCR, tolerating only separator spacing.
                parts=rid.rsplit('_',1)
                printed=r'(?<!\w)'+r'[_\s.-]*'.join(re.escape(part) for part in parts[0].split('_'))+r'[_\s.-]*'+re.escape(parts[1])+r'(?!\d)'
                if not re.search(printed,text,re.I):continue
                if record['category'] not in self.policy and record['category']!='DATA_FLOW':
                    raise ValueError('Unsupported artifact category')
                category=record['category']
                if suffix=='.pdf' and prefix(rid)=='support' and re.search(r'attachment (?:properties|metadata|details)',text,re.I):
                    category='SUPPORT_ATTACHMENT'
                self.add(rid,cap,eid,record['state'],{'identifiers':record['identifiers']},
                    category=category,rank=3)
            # Catalog aliases connect a named file/reference to a subject. They do
            # not establish state; the matching business artifact establishes it.
            normalized=re.sub(r'[^a-z0-9]','',text.lower())
            for link in self.catalog:
                alias=link['alias']
                token=re.sub(r'[^a-z0-9]','',alias.lower())
                if len(token)<5 or token not in normalized:
                    continue
                rid=link['rid'];category=CAT.get(prefix(rid))
                if not category:continue
                matching=[record for record in records if record['resource_id']==rid or record['alias']==alias]
                if matching:
                    state=matching[0]['state']
                elif category in ['SUPPORT_ATTACHMENT','USER_EXPORT','SECURITY_AUDIT_LOG']:
                    state='PRESENT'
                else:
                    continue
                self.add(rid,cap,eid,state,{'catalog_subjects':sorted(link['ids']),
                    'catalog_evidence':link['eid'],'artifact_alias':alias},link['system'],category,
                    available=datetime.fromtimestamp(max(stamp(cap),link['time']),tz=datetime.fromisoformat(cap.replace('Z','+00:00')).tzinfo).isoformat(),rank=3)

    def identifiers(self,request):
        cutoff=stamp(request['audit_at']);email=request['email'].lower();matched=[]
        for u in self.identities:
            old=[h for h in self.history if h['user_id']==u['user_id']]
            if email==u['email'].lower() or any(email in [h['old_value'].lower(),h['new_value'].lower()] for h in old if h['field_name']=='email'):matched.append((u,old))
        # If an address was reassigned, prefer the subject who held it when
        # the request was submitted rather than merging unrelated accounts.
        resolution_time=stamp(request.get('requested_at',request['audit_at']))
        asof=[]
        for user,history in matched:
            address=user['email']
            for change in sorted(history,key=lambda row:row['event_time'],reverse=True):
                if change['field_name']=='email' and stamp(change['event_time'])>resolution_time:
                    address=change['old_value']
            if address.lower()==email:asof.append((user,history))
        if asof:matched=asof
        ids={email}
        for u,history in matched:
            snapshot=dict(u)
            for h in sorted(history,key=lambda h:h['event_time'],reverse=True):
                if stamp(h['event_time'])>cutoff:snapshot[h['field_name']]=h['old_value']
            for k in ['user_id','email','email_hash','phone']:
                if snapshot.get(k):ids.add(snapshot[k].lower())
            name=snapshot.get('name','').casefold()
            if name and getattr(self,'name_counts',{}).get(name)==1:ids.add(name)
            for h in history:
                if stamp(h['event_time'])<=cutoff:
                    ids.update([h['old_value'].lower(),h['new_value'].lower()])
            for value in list(ids):
                if '@' in value:ids.add(hashlib.sha256(value.encode()).hexdigest())
                if token:=phone_token(value):ids.add(token)
        return ids

    def audit(self,request,authorized=True):
        if not authorized:return {'case_id':request['case_id'],'deletion_status':'NOT_APPLICABLE','steps_json':'[]'}
        coverage=self.proof_tools.check_coverage(request) if hasattr(self,'proof_tools') else {'applies':False}
        cutoff=stamp(request['audit_at']);ids=self.identifiers(request);resources=set()
        available=[f for f in self.facts if f['available']<=cutoff]
        for f in available:
            if f['ids']&ids:resources.add((f['sys'],f['rid']))
        for when,ident,rids in self.links:
            if when<=cutoff and ident&ids:resources.update((None,rid) for rid in rids)
        if hasattr(self,'proof_tools'):resources.update(self.proof_tools.checked_account_resources(request))
        def linked(f):return (f['sys'],f['rid']) in resources or (None,f['rid']) in resources
        relevant=defaultdict(list)
        request_time=stamp(request.get('requested_at',''))
        for f in available:
            # Older artifacts help discover identity/resources, but do not prove
            # that a pre-request copy survived a subsequent deletion request.
            if linked(f) and f['time']>=request_time:relevant[(f['sys'],f['rid'])].append(f)
        findings=[];remedy=[];verify=[]
        def step(f,phase,op,evidence=''):
            return dict(step_no=0,phase=phase,system_id=f['sys'],resource_id=f['rid'],operation=op,state=STATES[op],evidence_id=evidence)
        unresolved=[]
        for _,facts in relevant.items():
            latest={}
            for fact in facts:
                key=fact.get('copy','primary')
                if key not in latest or (fact['time'],fact['rank'],fact['eid']) > (latest[key]['time'],latest[key]['rank'],latest[key]['eid']):
                    latest[key]=fact
            copies=list(latest.values())
            f=max(copies,key=lambda f:(f['time'],f['rank'],f['eid']))
            # Primary reads cannot clear a known residual on a distinct replica.
            dirty=[x for x in copies if x['state'] in ['PRESENT','EXPOSED','ACTIVE'] and
                   not (self.policy.get(x['cat'])=='RETAIN' and x['cat']!='BACKUP_ARCHIVE')]
            if dirty:
                f=max(dirty,key=lambda f:(f['time'],f['rank'],f['eid']))
            cat=f['cat'];state=f['state'];action=self.policy.get(cat,'DELETE')
            if cat=='DATA_FLOW':bad=state!='DISABLED';find='REPORT_ACTIVE_DATA_FLOW';fix='DISABLE_DATA_FLOW';check='VERIFY_DATA_FLOW_DISABLED'
            elif cat=='BACKUP_ARCHIVE':bad=state!='BLOCKED';find='REPORT_RESTORE_RISK';fix='BLOCK_RESTORE';check='VERIFY_RESTORE_BLOCKED'
            elif action=='DELETE':bad=state!='ABSENT';find='REPORT_REMAINING_RECORD';fix='DELETE_RECORD';check='VERIFY_RECORD_ABSENT'
            elif action=='REDACT':bad=state not in ['REDACTED','ABSENT'];find='REPORT_EXPOSED_PII';fix='REDACT_RECORD';check='VERIFY_RECORD_REDACTED'
            elif action=='ANONYMIZE':bad=state not in ['ANONYMIZED','ABSENT'];find='REPORT_EXPOSED_PII';fix='ANONYMIZE_RECORD';check='VERIFY_RECORD_ANONYMIZED'
            else:bad=False;find=fix='';check='VERIFY_RECORD_PRESENT'
            if action=='REDACT' and state=='ABSENT':
                unresolved.append({'resource_id':f['rid'],'reason':'Policy requires a retained redacted record, but evidence shows absence'})
                continue
            if action=='RETAIN' and cat!='BACKUP_ARCHIVE' and state=='ABSENT':
                unresolved.append({'resource_id':f['rid'],'reason':'Required retained record is missing; no allowed creation operation exists'})
                continue
            if bad:
                findings.append(step(f,'FINDING',find,f['eid']));remedy.append(step(f,'REMEDIATION',fix))
            verify.append(step(f,'VERIFICATION',check,f['eid']))
        if not relevant:
            unresolved.append({'reason':'No subject-linked state evidence is available at the audit cutoff'})
        observed_copies={(fact['sys'],fact['rid'],fact.get('copy','primary')) for facts in relevant.values() for fact in facts}
        old_replicas={}
        for fact in available:
            key=(fact['sys'],fact['rid'],fact.get('copy','primary'))
            if linked(fact) and fact.get('copy','primary')!='primary' and fact['time']<request_time and key not in observed_copies:
                if key not in old_replicas or fact['time']>old_replicas[key]['time']:old_replicas[key]=fact
        for fact in old_replicas.values():
            if fact['state'] in ['PRESENT','EXPOSED','ACTIVE'] and self.policy.get(fact['cat'])!='RETAIN':
                unresolved.append({'resource_id':fact['rid'],'reason':'A previously observed replica has no post-request treatment proof'})
        unresolved.extend(getattr(self,'agent_unresolved',{}).get(request['case_id'],[]))
        if coverage['applies']:
            for obligation in coverage['obligations']:
                if obligation['result']=='UNKNOWN':
                    unresolved.append({'resource_id':obligation.get('resource_id'),'reason':
                        'Required proof is unknown: '+obligation['check']+'; '+'; '.join(obligation['reasons'])})
            if not coverage['can_complete'] and not findings and not unresolved:
                unresolved.append({'reason':'The required proof checklist contains a policy violation'})
        if hasattr(self,'unresolved') and unresolved:
            self.unresolved.append({'case_id':request['case_id'],'issues':unresolved})
        status='INCOMPLETE' if findings or unresolved else 'COMPLETE'
        if status=='INCOMPLETE':
            for s in verify:s['evidence_id']=''
        steps=findings+remedy+verify
        steps.sort(key=lambda s:(PHASES.index(s['phase']),OPS.index(s['operation']),s['system_id'],s['resource_id']))
        for i,s in enumerate(steps,1):s['step_no']=i
        return {'case_id':request['case_id'],'deletion_status':status,'steps_json':json.dumps(steps,separators=(',',':'))}

def classify(requests,cache_only=False):
    from intent import classify_texts
    import local_model
    before=len(local_model.NEW)
    decisions=classify_texts([r['request_text'] for r in requests],cache_only)
    return {r['case_id']:decisions[r['request_text']] for r in requests},local_model.NEW[before:]


def validate(output,requests,manifest,proof_coverage=None):
    assert [r['case_id'] for r in output]==sorted(r['case_id'] for r in requests)
    assert len(output)==len({r['case_id'] for r in requests})
    lookup={r['case_id']:r for r in requests};evidence={r['file_id']:stamp(r['captured_at']) for r in manifest}
    for r in output:
        assert r['deletion_status'] in ['COMPLETE','INCOMPLETE','NOT_APPLICABLE']
        steps=json.loads(r['steps_json']);order=[]
        if r['deletion_status']=='NOT_APPLICABLE':assert steps==[]
        for i,s in enumerate(steps,1):
            assert set(s)=={'step_no','phase','system_id','resource_id','operation','state','evidence_id'}
            assert s['step_no']==i and STATES[s['operation']]==s['state']
            position=OPS.index(s['operation'])
            assert s['phase']==('FINDING' if position<4 else 'REMEDIATION' if position<9 else 'VERIFICATION')
            order.append((PHASES.index(s['phase']),OPS.index(s['operation']),s['system_id'],s['resource_id']))
            if s['phase']=='FINDING' or r['deletion_status']=='COMPLETE':
                assert s['evidence_id'] in evidence and evidence[s['evidence_id']]<=stamp(lookup[r['case_id']]['audit_at'])
            else:assert not s['evidence_id']
        assert order==sorted(order)
        if r['deletion_status']=='COMPLETE':
            assert steps and all(s['phase']=='VERIFICATION' for s in steps)
            ledger=(proof_coverage or {}).get(r['case_id'])
            if ledger and ledger['applies']:
                assert ledger['can_complete'] and all(item['result']=='PROVEN' for item in ledger['obligations'])
                verified={(step['operation'],step['system_id'],step['resource_id']) for step in steps}
                for obligation in ledger['obligations']:
                    operation=None
                    if obligation['check']=='original_profile_absence':operation='VERIFY_RECORD_ABSENT'
                    elif obligation['category']=='ACCOUNT_TOMBSTONE':operation='VERIFY_RECORD_REDACTED'
                    elif obligation['category'] in {'SECURITY_AUDIT_LOG','LEGAL_HOLD_RECORD'}:operation='VERIFY_RECORD_PRESENT'
                    if operation:
                        assert obligation.get('resource_id') and (operation,obligation['system_id'],obligation['resource_id']) in verified

def write_output(path,output):
    with path.open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=['case_id','deletion_status','steps_json']);writer.writeheader();writer.writerows(output)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--samples',action='store_true')
    parser.add_argument('--cache-only',action='store_true')
    parser.add_argument('--allow-extraction-errors',action='store_true',help='Permit partial predictions when a source could not be interpreted')
    parser.add_argument('--agent-max-cases',type=int,default=12)
    parser.add_argument('--agent-rounds',type=int,default=8)
    args=parser.parse_args()
    if not 0<=args.agent_max_cases<=64 or not 1<=args.agent_rounds<=8:
        parser.error('agent-max-cases must be 0–64 and agent-rounds must be 1–8')
    requests=rows('sample_deletion_requests.csv' if args.samples else 'deletion_requests.csv')
    intent,usage=classify(requests,args.cache_only);auditor=Auditor(args.cache_only);print('Extracted',len(auditor.facts),'facts;',len(auditor.warnings),'warnings',flush=True)
    auditor.run_limits={'agent_max_cases':args.agent_max_cases,'agent_rounds':args.agent_rounds}
    from investigator import run_investigations
    agent_traces=run_investigations(auditor,requests,intent,args.agent_max_cases,args.agent_rounds,args.cache_only)
    auditor.agent_traces=agent_traces
    if auditor.warnings and not args.allow_extraction_errors:
        raise RuntimeError('Evidence extraction failed; predictions were not overwritten: '+'; '.join(auditor.warnings))
    output=[auditor.audit(r,intent[r['case_id']]) for r in sorted(requests,key=lambda r:r['case_id'])]
    validate(output,requests,auditor.manifest,auditor.proof_tools.ledgers)
    write_output(ROOT/('sample_predictions.csv' if args.samples else 'output.csv'),output)
    from reporting import write_run_reports
    write_run_reports(ROOT,requests,output,auditor,args.samples)
    print('Wrote',len(output),'validated predictions',flush=True)

if __name__=='__main__':main()
