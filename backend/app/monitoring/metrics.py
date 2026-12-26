"""Prometheus metrics, served at /metrics on the API port and not proxied to the public site."""

from prometheus_client import Counter, Gauge, Histogram

HTTP_SECONDS = Histogram("openhealth_http_request_seconds", "HTTP request duration", ["method", "route", "status"])
ANALYSES = Counter("openhealth_analyses_total", "Finished analyses", ["disease", "version", "outcome"])
INFERENCE_SECONDS = Histogram(
    "openhealth_inference_seconds", "Model time per analysis", ["disease"], buckets=(0.01, 0.05, 0.1, 0.5, 1, 2, 5, 10, 30, 60, 120)
)
INSIGHTS = Counter("openhealth_insights_total", "Reports written, by source. A fallback means the LLM failed.", ["source"])
CHATS = Counter("openhealth_chats_total", "Chat answers. 'page' means no language model could answer.", ["kind", "outcome"])
QUEUE_DEPTH = Gauge("openhealth_queue_depth", "Jobs waiting for a worker")
DRIFT = Gauge("openhealth_feature_drift_psi", "Largest PSI across a model's inputs", ["disease"])
