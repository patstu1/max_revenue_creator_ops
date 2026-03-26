"""Prometheus business metrics (import side-effect registers metrics)."""

from prometheus_client import Counter, Gauge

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

PUBLISH_LIFECYCLE_EVENTS = Counter(
    "creator_ops_publish_lifecycle_events_total",
    "Publish lifecycle transitions and outcomes",
    ["state", "source"],
)

WEBHOOK_SECURITY_EVENTS = Counter(
    "creator_ops_webhook_security_events_total",
    "Webhook verification outcomes by source",
    ["source", "result"],
)

CELERY_TASK_DLQ_TOTAL = Counter(
    "creator_ops_celery_task_dlq_total",
    "Tasks captured into dead-letter queue",
    ["task"],
)

CELERY_TASK_DLQ_DEPTH = Gauge(
    "creator_ops_celery_task_dlq_depth",
    "Approximate current Redis dead-letter queue depth",
)
