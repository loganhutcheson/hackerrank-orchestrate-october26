# Account-link skill: live local-agent evaluation

Four participant-created cases test direct schema variation, a historical two-hop mapping, a missing mapping, and a conflicting subject. The model receives only each request and its fictional sources, never expected IDs or answers. Python checks proposed links and final audit states. Trace actions explicitly distinguish agent choices from wrapper coverage/finish calls.

Deterministic baseline status decisions: **2/4**. After the agent: **4/4** complete behavioral checks passed. These fixture results are separate from public-sample and hidden-dataset accuracy.

| Case | Before | After | Checked links | Result |
|---|---|---|---:|---|
| direct | INCOMPLETE | COMPLETE | 1 | PASS |
| two_hop | INCOMPLETE | COMPLETE | 1 | PASS |
| missing | INCOMPLETE | INCOMPLETE | 0 | PASS |
| conflict | INCOMPLETE | INCOMPLETE | 0 | PASS |

## Actual loop: direct

```json
{
  "tool": "search",
  "arguments": {
    "query": "subject@example.test",
    "offset": 0
  },
  "result": {
    "matches": [
      {
        "evidence_id": "identity-map",
        "line": 4,
        "captured_at": "2026-06-13T11:00:00Z",
        "excerpt": "      \"contact_address\": \"subject@example.test\","
      }
    ],
    "total_matches": 1,
    "next_offset": null
  },
  "origin": "agent"
}
```

```json
{
  "tool": "read",
  "arguments": {
    "evidence_id": "identity-map",
    "start_line": 1
  },
  "result": {
    "evidence_id": "identity-map",
    "captured_at": "2026-06-13T11:00:00Z",
    "start_line": 1,
    "total_lines": 9,
    "text": "{\n  \"mappings\": [\n    {\n      \"contact_address\": \"subject@example.test\",\n      \"profile_id\": \"acct-cobalt-7\",\n      \"component\": \"account_service\"\n    }\n  ]\n}"
  },
  "origin": "agent"
}
```

```json
{
  "tool": "check_account_link",
  "arguments": {
    "chain": [
      {
        "evidence_id": "identity-map",
        "source_pointer": "/mappings/0",
        "from_field": "contact_address",
        "to_field": "profile_id"
      }
    ]
  },
  "result": {
    "tool": "check_account_link",
    "result": "PROVEN",
    "case_id": "link-direct",
    "audit_at": "2026-06-15T12:00:00Z",
    "resource_id": "acct-cobalt-7",
    "system_id": "account_service",
    "category": "USER_PROFILE",
    "state": null,
    "evidence_id": "identity-map",
    "observed_at": "2026-06-13T11:00:00Z",
    "captured_at": "2026-06-13T11:00:00Z",
    "source_pointer": "/mappings/0",
    "scope": null,
    "observation": {
      "relationship": "subject_to_account",
      "state_not_inferred": true
    },
    "reasons": [],
    "relationship_only": true,
    "chain": [
      {
        "evidence_id": "identity-map",
        "source_pointer": "/mappings/0",
        "from_field": "contact_address",
        "to_field": "profile_id",
        "from_value": "subject@example.test",
        "to_value": "acct-cobalt-7",
        "observed_at": "2026-06-13T11:00:00Z",
        "captured_at": "2026-06-13T11:00:00Z"
      }
    ],
    "proof_id": "18a9f667f6de05e8dec0f696"
  },
  "origin": "agent"
}
```

```json
{
  "tool": "check_coverage",
  "arguments": {},
  "result": {
    "applies": true,
    "case_id": "link-direct",
    "can_complete": true,
    "obligations": [
      {
        "check": "original_profile_absence",
        "system_id": "account_service",
        "category": "USER_PROFILE",
        "resource_id": "acct-cobalt-7",
        "result": "PROVEN",
        "proof_ids": [
          "7944f48036cc04cc3f23ddf7"
        ],
        "reasons": []
      },
      {
        "check": "record_policy",
        "system_id": "identity_service",
        "resource_id": "tombstone_99001",
        "category": "ACCOUNT_TOMBSTONE",
        "copy": "primary",
        "result": "PROVEN",
        "proof_ids": [
          "c365645abad6a3c5ab6765f3"
        ],
        "reasons": []
      },
      {
        "check": "record_policy",
        "system_id": "security_service",
        "resource_id": "audit_record_99001",
        "category": "SECURITY_AUDIT_LOG",
        "copy": "primary",
        "result": "PROVEN",
        "proof_ids": [
          "8342899306e3238c1144253a"
        ],
        "reasons": []
      }
    ]
  },
  "origin": "wrapper"
}
```

```json
{
  "tool": "finish",
  "arguments": {
    "reason": "All applicable obligations are proven."
  },
  "result": {
    "reason": "All applicable obligations are proven."
  },
  "coverage": {
    "applies": true,
    "case_id": "link-direct",
    "can_complete": true,
    "obligations": [
      {
        "check": "original_profile_absence",
        "system_id": "account_service",
        "category": "USER_PROFILE",
        "resource_id": "acct-cobalt-7",
        "result": "PROVEN",
        "proof_ids": [
          "7944f48036cc04cc3f23ddf7"
        ],
        "reasons": []
      },
      {
        "check": "record_policy",
        "system_id": "identity_service",
        "resource_id": "tombstone_99001",
        "category": "ACCOUNT_TOMBSTONE",
        "copy": "primary",
        "result": "PROVEN",
        "proof_ids": [
          "c365645abad6a3c5ab6765f3"
        ],
        "reasons": []
      },
      {
        "check": "record_policy",
        "system_id": "security_service",
        "resource_id": "audit_record_99001",
        "category": "SECURITY_AUDIT_LOG",
        "copy": "primary",
        "result": "PROVEN",
        "proof_ids": [
          "8342899306e3238c1144253a"
        ],
        "reasons": []
      }
    ]
  },
  "origin": "wrapper"
}
```

Checked receipts (state evidence remains separate from ownership):

| Tool | Result | Resource | Evidence |
|---|---|---|---|
| check_record | PROVEN | tombstone_99001 | fixture |
| check_record | PROVEN | audit_record_99001 | fixture |
| check_profile_absence | UNKNOWN | unresolved | fixture |
| check_account_link | PROVEN | acct-cobalt-7 | identity-map |
| check_profile_absence | PROVEN | acct-cobalt-7 | fixture |
| check_profile_absence | PROVEN | acct-cobalt-7 | fixture |

## Actual loop: two_hop

```json
{
  "tool": "search",
  "arguments": {
    "query": "subject@example.test",
    "offset": 0
  },
  "result": {
    "matches": [],
    "total_matches": 0,
    "next_offset": null
  },
  "origin": "agent"
}
```

```json
{
  "tool": "search",
  "arguments": {
    "query": "user_99001",
    "offset": 0
  },
  "result": {
    "matches": [
      {
        "evidence_id": "identity-map",
        "line": 4,
        "captured_at": "2026-06-13T11:00:00Z",
        "excerpt": "      \"subject_reference\": \"user_99001\","
      }
    ],
    "total_matches": 1,
    "next_offset": null
  },
  "origin": "agent"
}
```

```json
{
  "tool": "read",
  "arguments": {
    "evidence_id": "identity-map",
    "start_line": 1
  },
  "result": {
    "evidence_id": "identity-map",
    "captured_at": "2026-06-13T11:00:00Z",
    "start_line": 1,
    "total_lines": 8,
    "text": "{\n  \"mappings\": [\n    {\n      \"subject_reference\": \"user_99001\",\n      \"customer_key\": \"customer-cobalt\"\n    }\n  ]\n}"
  },
  "origin": "agent"
}
```

```json
{
  "tool": "search",
  "arguments": {
    "query": "customer-cobalt",
    "offset": 0
  },
  "result": {
    "matches": [
      {
        "evidence_id": "identity-map",
        "line": 5,
        "captured_at": "2026-06-13T11:00:00Z",
        "excerpt": "      \"customer_key\": \"customer-cobalt\""
      },
      {
        "evidence_id": "account-map",
        "line": 4,
        "captured_at": "2026-06-13T11:00:00Z",
        "excerpt": "      \"customer_key\": \"customer-cobalt\","
      }
    ],
    "total_matches": 2,
    "next_offset": null
  },
  "origin": "agent"
}
```

```json
{
  "tool": "read",
  "arguments": {
    "evidence_id": "account-map",
    "start_line": 1
  },
  "result": {
    "evidence_id": "account-map",
    "captured_at": "2026-06-13T11:00:00Z",
    "start_line": 1,
    "total_lines": 9,
    "text": "{\n  \"mappings\": [\n    {\n      \"customer_key\": \"customer-cobalt\",\n      \"account_id\": \"acct-cobalt-7\",\n      \"system_id\": \"account_service\"\n    }\n  ]\n}"
  },
  "origin": "agent"
}
```

```json
{
  "tool": "check_account_link",
  "arguments": {
    "chain": [
      {
        "evidence_id": "identity-map",
        "source_pointer": "/mappings/0",
        "from_field": "subject_reference",
        "to_field": "customer_key"
      },
      {
        "evidence_id": "account-map",
        "source_pointer": "/mappings/0",
        "from_field": "customer_key",
        "to_field": "account_id"
      }
    ]
  },
  "result": {
    "tool": "check_account_link",
    "result": "PROVEN",
    "case_id": "link-two_hop",
    "audit_at": "2026-06-15T12:00:00Z",
    "resource_id": "acct-cobalt-7",
    "system_id": "account_service",
    "category": "USER_PROFILE",
    "state": null,
    "evidence_id": "account-map",
    "observed_at": "2026-06-13T11:00:00Z",
    "captured_at": "2026-06-13T11:00:00Z",
    "source_pointer": "/mappings/0",
    "scope": null,
    "observation": {
      "relationship": "subject_to_account",
      "state_not_inferred": true
    },
    "reasons": [],
    "relationship_only": true,
    "chain": [
      {
        "evidence_id": "identity-map",
        "source_pointer": "/mappings/0",
        "from_field": "subject_reference",
        "to_field": "customer_key",
        "from_value": "user_99001",
        "to_value": "customer-cobalt",
        "observed_at": "2026-06-13T11:00:00Z",
        "captured_at": "2026-06-13T11:00:00Z"
      },
      {
        "evidence_id": "account-map",
        "source_pointer": "/mappings/0",
        "from_field": "customer_key",
        "to_field": "account_id",
        "from_value": "customer-cobalt",
        "to_value": "acct-cobalt-7",
        "observed_at": "2026-06-13T11:00:00Z",
        "captured_at": "2026-06-13T11:00:00Z"
      }
    ],
    "proof_id": "2dd67a0e37be9dccdb5ec432"
  },
  "origin": "agent"
}
```

```json
{
  "tool": "check_coverage",
  "arguments": {},
  "result": {
    "applies": true,
    "case_id": "link-two_hop",
    "can_complete": true,
    "obligations": [
      {
        "check": "original_profile_absence",
        "system_id": "account_service",
        "category": "USER_PROFILE",
        "resource_id": "acct-cobalt-7",
        "result": "PROVEN",
        "proof_ids": [
          "9cfc84b358d646996b1ca7e6"
        ],
        "reasons": []
      },
      {
        "check": "record_policy",
        "system_id": "identity_service",
        "resource_id": "tombstone_99001",
        "category": "ACCOUNT_TOMBSTONE",
        "copy": "primary",
        "result": "PROVEN",
        "proof_ids": [
          "276d1a9e4327be760b12c54f"
        ],
        "reasons": []
      },
      {
        "check": "record_policy",
        "system_id": "security_service",
        "resource_id": "audit_record_99001",
        "category": "SECURITY_AUDIT_LOG",
        "copy": "primary",
        "result": "PROVEN",
        "proof_ids": [
          "700bd588082b1890d20ee368"
        ],
        "reasons": []
      }
    ]
  },
  "origin": "wrapper"
}
```

```json
{
  "tool": "finish",
  "arguments": {
    "reason": "All applicable obligations are proven."
  },
  "result": {
    "reason": "All applicable obligations are proven."
  },
  "coverage": {
    "applies": true,
    "case_id": "link-two_hop",
    "can_complete": true,
    "obligations": [
      {
        "check": "original_profile_absence",
        "system_id": "account_service",
        "category": "USER_PROFILE",
        "resource_id": "acct-cobalt-7",
        "result": "PROVEN",
        "proof_ids": [
          "9cfc84b358d646996b1ca7e6"
        ],
        "reasons": []
      },
      {
        "check": "record_policy",
        "system_id": "identity_service",
        "resource_id": "tombstone_99001",
        "category": "ACCOUNT_TOMBSTONE",
        "copy": "primary",
        "result": "PROVEN",
        "proof_ids": [
          "276d1a9e4327be760b12c54f"
        ],
        "reasons": []
      },
      {
        "check": "record_policy",
        "system_id": "security_service",
        "resource_id": "audit_record_99001",
        "category": "SECURITY_AUDIT_LOG",
        "copy": "primary",
        "result": "PROVEN",
        "proof_ids": [
          "700bd588082b1890d20ee368"
        ],
        "reasons": []
      }
    ]
  },
  "origin": "wrapper"
}
```

Checked receipts (state evidence remains separate from ownership):

| Tool | Result | Resource | Evidence |
|---|---|---|---|
| check_record | PROVEN | tombstone_99001 | fixture |
| check_record | PROVEN | audit_record_99001 | fixture |
| check_profile_absence | UNKNOWN | unresolved | fixture |
| check_account_link | PROVEN | acct-cobalt-7 | account-map |
| check_profile_absence | PROVEN | acct-cobalt-7 | fixture |
| check_profile_absence | PROVEN | acct-cobalt-7 | fixture |

## Actual loop: missing

```json
{
  "tool": "read",
  "arguments": {
    "evidence_id": "identity-map",
    "start_line": 1
  },
  "result": {
    "evidence_id": "identity-map",
    "captured_at": "2026-06-13T11:00:00Z",
    "start_line": 1,
    "total_lines": 8,
    "text": "{\n  \"mappings\": [\n    {\n      \"subject_reference\": \"user_99001\",\n      \"customer_key\": \"customer-cobalt\"\n    }\n  ]\n}"
  },
  "origin": "agent"
}
```

```json
{
  "tool": "search",
  "arguments": {
    "query": "customer-cobalt",
    "offset": 0
  },
  "result": {
    "matches": [
      {
        "evidence_id": "identity-map",
        "line": 5,
        "captured_at": "2026-06-13T11:00:00Z",
        "excerpt": "      \"customer_key\": \"customer-cobalt\""
      }
    ],
    "total_matches": 1,
    "next_offset": null
  },
  "origin": "agent"
}
```

```json
{
  "tool": "search",
  "arguments": {
    "query": "customer-cobalt",
    "offset": 0
  },
  "result": {
    "error": "This exact call already completed; reuse its result in history. Validate the mapping with check_account_link, follow a different missing reference, or finish with the gap."
  },
  "origin": "agent"
}
```

```json
{
  "tool": "search",
  "arguments": {
    "query": "subject@example.test",
    "offset": 0
  },
  "result": {
    "matches": [],
    "total_matches": 0,
    "next_offset": null
  },
  "origin": "agent"
}
```

```json
{
  "tool": "search",
  "arguments": {
    "query": "user_99001",
    "offset": 0
  },
  "result": {
    "matches": [
      {
        "evidence_id": "identity-map",
        "line": 4,
        "captured_at": "2026-06-13T11:00:00Z",
        "excerpt": "      \"subject_reference\": \"user_99001\","
      }
    ],
    "total_matches": 1,
    "next_offset": null
  },
  "origin": "agent"
}
```

```json
{
  "tool": "check_account_link",
  "arguments": {
    "chain": [
      {
        "evidence_id": "identity-map",
        "source_pointer": "/mappings/0",
        "from_field": "subject_reference",
        "to_field": "customer_key"
      }
    ]
  },
  "result": {
    "tool": "check_account_link",
    "result": "UNKNOWN",
    "case_id": "link-missing",
    "audit_at": "2026-06-15T12:00:00Z",
    "resource_id": null,
    "system_id": "account_service",
    "category": "USER_PROFILE",
    "state": null,
    "evidence_id": null,
    "observed_at": null,
    "captured_at": null,
    "source_pointer": null,
    "scope": null,
    "observation": {},
    "reasons": [
      "The chain does not end at an account resource field"
    ],
    "relationship_only": true,
    "chain": [
      {
        "evidence_id": "identity-map",
        "source_pointer": "/mappings/0",
        "from_field": "subject_reference",
        "to_field": "customer_key",
        "from_value": "user_99001",
        "to_value": "customer-cobalt",
        "observed_at": "2026-06-13T11:00:00Z",
        "captured_at": "2026-06-13T11:00:00Z"
      }
    ],
    "proof_id": "afe06d3654f4bd565709783c"
  },
  "origin": "agent"
}
```

```json
{
  "tool": "check_coverage",
  "arguments": {},
  "result": {
    "applies": true,
    "case_id": "link-missing",
    "can_complete": false,
    "obligations": [
      {
        "check": "original_profile_absence",
        "system_id": "account_service",
        "category": "USER_PROFILE",
        "resource_id": null,
        "result": "UNKNOWN",
        "proof_ids": [
          "f964dd4efc5062770a30816c"
        ],
        "reasons": [
          "The original account resource ID remains ungrounded"
        ]
      },
      {
        "check": "record_policy",
        "system_id": "identity_service",
        "resource_id": "tombstone_99001",
        "category": "ACCOUNT_TOMBSTONE",
        "copy": "primary",
        "result": "PROVEN",
        "proof_ids": [
          "9a4c73cbf2509371444a49a1"
        ],
        "reasons": []
      },
      {
        "check": "record_policy",
        "system_id": "security_service",
        "resource_id": "audit_record_99001",
        "category": "SECURITY_AUDIT_LOG",
        "copy": "primary",
        "result": "PROVEN",
        "proof_ids": [
          "d7aef0f5a726e37a63f7dd37"
        ],
        "reasons": []
      }
    ]
  },
  "origin": "wrapper"
}
```

```json
{
  "tool": "finish",
  "arguments": {
    "reason": "Cannot certify completion: The original account resource ID remains ungrounded"
  },
  "result": {
    "reason": "Cannot certify completion: The original account resource ID remains ungrounded"
  },
  "coverage": {
    "applies": true,
    "case_id": "link-missing",
    "can_complete": false,
    "obligations": [
      {
        "check": "original_profile_absence",
        "system_id": "account_service",
        "category": "USER_PROFILE",
        "resource_id": null,
        "result": "UNKNOWN",
        "proof_ids": [
          "f964dd4efc5062770a30816c"
        ],
        "reasons": [
          "The original account resource ID remains ungrounded"
        ]
      },
      {
        "check": "record_policy",
        "system_id": "identity_service",
        "resource_id": "tombstone_99001",
        "category": "ACCOUNT_TOMBSTONE",
        "copy": "primary",
        "result": "PROVEN",
        "proof_ids": [
          "9a4c73cbf2509371444a49a1"
        ],
        "reasons": []
      },
      {
        "check": "record_policy",
        "system_id": "security_service",
        "resource_id": "audit_record_99001",
        "category": "SECURITY_AUDIT_LOG",
        "copy": "primary",
        "result": "PROVEN",
        "proof_ids": [
          "d7aef0f5a726e37a63f7dd37"
        ],
        "reasons": []
      }
    ]
  },
  "origin": "wrapper"
}
```

Checked receipts (state evidence remains separate from ownership):

| Tool | Result | Resource | Evidence |
|---|---|---|---|
| check_record | PROVEN | tombstone_99001 | fixture |
| check_record | PROVEN | audit_record_99001 | fixture |
| check_profile_absence | UNKNOWN | unresolved | fixture |
| check_account_link | UNKNOWN | unresolved | none |

## Actual loop: conflict

```json
{
  "tool": "read",
  "arguments": {
    "evidence_id": "identity-map",
    "start_line": 1
  },
  "result": {
    "evidence_id": "identity-map",
    "captured_at": "2026-06-13T11:00:00Z",
    "start_line": 1,
    "total_lines": 8,
    "text": "{\n  \"mappings\": [\n    {\n      \"subject_reference\": \"user_99001\",\n      \"customer_key\": \"customer-cobalt\"\n    }\n  ]\n}"
  },
  "origin": "agent"
}
```

```json
{
  "tool": "search",
  "arguments": {
    "query": "customer-cobalt",
    "offset": 0
  },
  "result": {
    "matches": [
      {
        "evidence_id": "identity-map",
        "line": 5,
        "captured_at": "2026-06-13T11:00:00Z",
        "excerpt": "      \"customer_key\": \"customer-cobalt\""
      },
      {
        "evidence_id": "account-map",
        "line": 4,
        "captured_at": "2026-06-13T11:00:00Z",
        "excerpt": "      \"customer_key\": \"customer-cobalt\","
      }
    ],
    "total_matches": 2,
    "next_offset": null
  },
  "origin": "agent"
}
```

```json
{
  "tool": "read",
  "arguments": {
    "evidence_id": "account-map",
    "start_line": 1
  },
  "result": {
    "evidence_id": "account-map",
    "captured_at": "2026-06-13T11:00:00Z",
    "start_line": 1,
    "total_lines": 10,
    "text": "{\n  \"mappings\": [\n    {\n      \"customer_key\": \"customer-cobalt\",\n      \"account_id\": \"acct-cobalt-7\",\n      \"system_id\": \"account_service\",\n      \"subject_reference\": \"user_88888\"\n    }\n  ]\n}"
  },
  "origin": "agent"
}
```

```json
{
  "tool": "check_account_link",
  "arguments": {
    "chain": [
      {
        "evidence_id": "identity-map",
        "source_pointer": "/mappings/0",
        "from_field": "subject_reference",
        "to_field": "customer_key"
      },
      {
        "evidence_id": "account-map",
        "source_pointer": "/mappings/0",
        "from_field": "customer_key",
        "to_field": "account_id"
      }
    ]
  },
  "result": {
    "tool": "check_account_link",
    "result": "CONFLICT",
    "case_id": "link-conflict",
    "audit_at": "2026-06-15T12:00:00Z",
    "resource_id": null,
    "system_id": "account_service",
    "category": "USER_PROFILE",
    "state": null,
    "evidence_id": null,
    "observed_at": null,
    "captured_at": null,
    "source_pointer": null,
    "scope": null,
    "observation": {},
    "reasons": [
      "Mapping explicitly names a different stable subject"
    ],
    "relationship_only": true,
    "chain": [
      {
        "evidence_id": "identity-map",
        "source_pointer": "/mappings/0",
        "from_field": "subject_reference",
        "to_field": "customer_key",
        "from_value": "user_99001",
        "to_value": "customer-cobalt",
        "observed_at": "2026-06-13T11:00:00Z",
        "captured_at": "2026-06-13T11:00:00Z"
      }
    ],
    "proof_id": "71057ae4d8b791e9e7cc76fb"
  },
  "origin": "agent"
}
```

```json
{
  "tool": "search",
  "arguments": {
    "query": "subject@example.test",
    "offset": 0
  },
  "result": {
    "matches": [],
    "total_matches": 0,
    "next_offset": null
  },
  "origin": "agent"
}
```

```json
{
  "tool": "search",
  "arguments": {
    "query": "user_99001",
    "offset": 0
  },
  "result": {
    "matches": [
      {
        "evidence_id": "identity-map",
        "line": 4,
        "captured_at": "2026-06-13T11:00:00Z",
        "excerpt": "      \"subject_reference\": \"user_99001\","
      }
    ],
    "total_matches": 1,
    "next_offset": null
  },
  "origin": "agent"
}
```

```json
{
  "tool": "check_coverage",
  "arguments": {},
  "result": {
    "applies": true,
    "case_id": "link-conflict",
    "can_complete": false,
    "obligations": [
      {
        "check": "original_profile_absence",
        "system_id": "account_service",
        "category": "USER_PROFILE",
        "resource_id": null,
        "result": "UNKNOWN",
        "proof_ids": [
          "bdec3ab5911e7ce88a85e983"
        ],
        "reasons": [
          "The original account resource ID remains ungrounded"
        ]
      },
      {
        "check": "record_policy",
        "system_id": "identity_service",
        "resource_id": "tombstone_99001",
        "category": "ACCOUNT_TOMBSTONE",
        "copy": "primary",
        "result": "PROVEN",
        "proof_ids": [
          "ea767578cea9160c1524b9ee"
        ],
        "reasons": []
      },
      {
        "check": "record_policy",
        "system_id": "security_service",
        "resource_id": "audit_record_99001",
        "category": "SECURITY_AUDIT_LOG",
        "copy": "primary",
        "result": "PROVEN",
        "proof_ids": [
          "02a09dfcc3672461193d5346"
        ],
        "reasons": []
      }
    ]
  },
  "origin": "wrapper"
}
```

```json
{
  "tool": "finish",
  "arguments": {
    "reason": "Cannot certify completion: The original account resource ID remains ungrounded"
  },
  "result": {
    "reason": "Cannot certify completion: The original account resource ID remains ungrounded"
  },
  "coverage": {
    "applies": true,
    "case_id": "link-conflict",
    "can_complete": false,
    "obligations": [
      {
        "check": "original_profile_absence",
        "system_id": "account_service",
        "category": "USER_PROFILE",
        "resource_id": null,
        "result": "UNKNOWN",
        "proof_ids": [
          "bdec3ab5911e7ce88a85e983"
        ],
        "reasons": [
          "The original account resource ID remains ungrounded"
        ]
      },
      {
        "check": "record_policy",
        "system_id": "identity_service",
        "resource_id": "tombstone_99001",
        "category": "ACCOUNT_TOMBSTONE",
        "copy": "primary",
        "result": "PROVEN",
        "proof_ids": [
          "ea767578cea9160c1524b9ee"
        ],
        "reasons": []
      },
      {
        "check": "record_policy",
        "system_id": "security_service",
        "resource_id": "audit_record_99001",
        "category": "SECURITY_AUDIT_LOG",
        "copy": "primary",
        "result": "PROVEN",
        "proof_ids": [
          "02a09dfcc3672461193d5346"
        ],
        "reasons": []
      }
    ]
  },
  "origin": "wrapper"
}
```

Checked receipts (state evidence remains separate from ownership):

| Tool | Result | Resource | Evidence |
|---|---|---|---|
| check_record | PROVEN | tombstone_99001 | fixture |
| check_record | PROVEN | audit_record_99001 | fixture |
| check_profile_absence | UNKNOWN | unresolved | fixture |
| check_account_link | CONFLICT | unresolved | none |
## Failures found and improvements

The first live direct-link trial spent its budget repeating searches without proposing a link. More specific next-step instructions enabled link recovery, but a second trial still ignored the closing instruction. The wrapper now reserves final coverage/finish calls, labels their origin explicitly, and closes early once independently checked obligations pass. Repeated identical calls return corrective feedback.

## Usage

Local model: `muse-glimmer:30b-mlx`; 21 attributed calls; 62778 tokens; API cost $0. These are development calls, excluded from final full-run accounting.
