package agent_control_plane

import future.keywords.if
import future.keywords.in

default decision := "deny"

classification_level := {"public": 0, "internal": 1, "confidential": 2, "restricted": 3}

environment_matches if {
    object.get(input.agent, "env", input.env) == input.env
}

under_hourly_cap if {
    input.call_count < object.get(input.tool, "hourly_call_cap", 1000)
}

classification_allowed if {
    agent_ceiling := object.get(input.agent, "classification_ceiling", "restricted")
    tool_classification := object.get(input.tool, "data_classification", "public")
    classification_level[tool_classification] <= classification_level[agent_ceiling]
}

sql_is_read_only if {
    input.tool.name != "sql.query"
}

sql_is_read_only if {
    input.tool.name == "sql.query"
    query := lower(trim_space(object.get(input.args, "query", "")))
    startswith(query, "select")
    not regex.match(`(?i)\b(insert|update|delete|drop|alter|truncate|create|grant|revoke)\b`, query)
}

base_allowed if {
    environment_matches
    under_hourly_cap
    classification_allowed
    sql_is_read_only
}

decision := "allow" if {
    base_allowed
    input.tool.risk_tier in {"read", "write"}
}

decision := "require_approval" if {
    base_allowed
    input.tool.risk_tier in {"destructive", "external"}
}
