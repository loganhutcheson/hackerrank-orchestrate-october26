# Tombstone tool replay

Request: `case_31`. This replay reads the request and participant evidence only; it never reads sample_output.csv or expected resource IDs.

Result: **INCOMPLETE**. The proof gate can certify completion: **False**. Stop reason: **wrapper_closed**.

| Obligation | Result | Resource | Reasons |
|---|---|---|---|
| original_profile_absence / USER_PROFILE | UNKNOWN | unresolved | Capture does not explicitly declare complete coverage and its scope; The original account resource ID remains ungrounded |
| record_policy / ACCOUNT_TOMBSTONE | PROVEN | tombstone_440 | Source-backed check |
| record_policy / SECURITY_AUDIT_LOG | PROVEN | audit_record_6909 | Source-backed check |

## Python wrapper receipts (deduplicated)

| Tool | Evidence | Resource | Result | Source location |
|---|---|---|---|---|
| check_profile_absence | evidence_51 | unresolved | UNKNOWN | /snapshots/0/records |
| check_record | evidence_51 | tombstone_440 | PROVEN | /snapshots/1/records/0 |
| check_record | evidence_51 | audit_record_6909 | PROVEN | /snapshots/2/records/0 |

## Actual tool calls (agent and wrapper)

### 1. search (agent)

```json
{
  "tool": "search",
  "arguments": {
    "query": "user_541",
    "offset": 0
  }
}
```

### 2. read (agent)

```json
{
  "tool": "read",
  "arguments": {
    "evidence_id": "evidence_51",
    "start_line": 1
  }
}
```

### 3. search (agent)

```json
{
  "tool": "search",
  "arguments": {
    "query": "a.eze08@gmail.com",
    "offset": 0
  }
}
```

### 4. search (agent)

```json
{
  "tool": "search",
  "arguments": {
    "query": "+234 803 052 7943",
    "offset": 0
  }
}
```

### 5. search (agent)

```json
{
  "tool": "search",
  "arguments": {
    "query": "1b7bf5a90890498cc6b7d2b50b0580ad1dbfaee7766f5d09cd87ecb548533e9e",
    "offset": 0
  }
}
```

### 6. check_coverage (agent)

```json
{
  "tool": "check_coverage",
  "arguments": {}
}
```

### 7. check_coverage (wrapper)

```json
{
  "tool": "check_coverage",
  "arguments": {}
}
```

### 8. finish (wrapper)

```json
{
  "tool": "finish",
  "arguments": {
    "reason": "Cannot certify completion: Capture does not explicitly declare complete coverage and its scope; The original account resource ID remains ungrounded"
  }
}
```


## Interpretation

Null identifier fields are checked directly; they do not require a literal redacted marker. Empty profile collections are preserved and inspected. They are not automatically accepted as absence proof: the tool must establish capture eligibility, scope completeness and the original resource identity. Missing metadata or a missing identity link remains UNKNOWN and prevents COMPLETE. No resource ID is constructed from case numbering or a deletion worker success claim. The account-link skill searches eligible activity rows as well as evidence and checks proposed mapping chains. Python owns the final coverage/finish sequence; its actions are labeled separately from model choices.
