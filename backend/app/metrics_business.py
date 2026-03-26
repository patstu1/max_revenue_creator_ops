"""Prometheus business counters (import side-effect registers metrics)."""

from prometheus_client import Counter

INCIDENT_ALERTS = Counter(
    "creator_ops_incident_alerts_total",
    "Incident notifications to PagerDuty/Opsgenie/generic webhook",
    ["provider", "result"],
)

STRIPE_WEBHOOK_DUPLICATES = Counter(
    "creator_ops_stripe_webhook_duplicates_total",
    "Stripe webhook deliveries skipped as already processed",
)

OPS_LLM_CACHE_HITS = Counter(
    "creator_ops_ops_advisor_llm_cache_hits_total",
    "AI Ops Advisor LLM responses served from Redis cache",
)

OPS_LLM_CACHE_MISSES = Counter(
    "creator_ops_ops_advisor_llm_cache_misses_total",
    "AI Ops Advisor LLM cache misses (OpenAI called)",
)
