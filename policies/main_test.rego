package agent_control_plane

import future.keywords.if

base_input := {"agent": {"env": "dev", "classification_ceiling": "confidential"}, "tool": {"name": "github.read_issue", "risk_tier": "read", "data_classification": "internal", "hourly_call_cap": 10}, "args": {}, "env": "dev", "call_count": 0}

test_read_allowed if { decision with input as base_input == "allow" }
test_environment_mismatch_denied if { decision with input as object.union(base_input, {"env": "prod"}) == "deny" }
test_hourly_cap_denied if { decision with input as object.union(base_input, {"call_count": 10}) == "deny" }

test_read_only_sql_allowed if {
    value := object.union(base_input, {"tool": {"name": "sql.query", "risk_tier": "read"}, "args": {"query": "SELECT 1"}})
    decision with input as value == "allow"
}

test_mutating_sql_denied if {
    value := object.union(base_input, {"tool": {"name": "sql.query", "risk_tier": "read"}, "args": {"query": "DROP TABLE users"}})
    decision with input as value == "deny"
}

test_destructive_requires_approval if {
    value := object.union(base_input, {"tool": {"name": "sql.drop_table", "risk_tier": "destructive"}})
    decision with input as value == "require_approval"
}

test_classification_ceiling_denied if {
    value := object.union(base_input, {"tool": {"name": "github.read_issue", "risk_tier": "read", "data_classification": "restricted"}})
    decision with input as value == "deny"
}
