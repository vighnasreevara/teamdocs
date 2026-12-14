"""Prometheus metrics. Exposed at GET /metrics.

RED metrics (rate, errors, duration) per route, plus domain counters that
answer product questions: are people creating, sharing, importing; how often
do saves conflict; how often is access denied.
"""

from __future__ import annotations

from prometheus_client import CollectorRegistry, Counter, Histogram

REGISTRY = CollectorRegistry(auto_describe=True)

HTTP_REQUESTS = Counter(
    "teamdocs_http_requests_total", "HTTP requests", ["method", "route", "status"], registry=REGISTRY
)
HTTP_LATENCY = Histogram(
    "teamdocs_http_request_duration_seconds",
    "HTTP request latency",
    ["method", "route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
    registry=REGISTRY,
)
DOCUMENTS_CREATED = Counter(
    "teamdocs_documents_created_total", "Documents created", ["source"], registry=REGISTRY
)
DOCUMENT_SAVES = Counter("teamdocs_document_saves_total", "Content saves", ["outcome"], registry=REGISTRY)
SHARES = Counter("teamdocs_shares_total", "Share operations", ["action"], registry=REGISTRY)
IMPORTS = Counter("teamdocs_imports_total", "File imports", ["outcome"], registry=REGISTRY)
AUTHZ_DENIED = Counter(
    "teamdocs_authz_denied_total", "Authorization denials", ["permission", "reason"], registry=REGISTRY
)
CLIENT_ERRORS = Counter("teamdocs_client_errors_total", "Errors reported by browsers", registry=REGISTRY)
