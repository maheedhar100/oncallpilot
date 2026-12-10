"""Scenario catalog for ShopSim.

Each scenario describes an incident in a small e-commerce system: alerts, metric
faults, logs, deploys, how each remediation action affects the system, and the
ground truth used by the evaluation harness. Times are minute offsets relative to
the moment the incident is opened (t=0); negative means "in the past".
"""
from __future__ import annotations

from dataclasses import dataclass, field

TOPOLOGY: dict[str, list[str]] = {
    "web": ["checkout", "cart", "search", "inventory"],
    "checkout": ["payments", "inventory", "orders-db", "cart"],
    "payments": ["payflow", "orders-db"],
    "cart": ["cart-redis"],
    "inventory": ["orders-db"],
    "search": [],
    "report-exporter": ["orders-db"],
    "orders-db": [],
    "cart-redis": [],
    "payflow": [],  # external payment gateway (primary)
}
EXTERNAL = {"payflow"}
DATASTORES = {"orders-db": "postgres", "cart-redis": "redis"}

# Healthy baselines per (service, metric)
BASELINES: dict[tuple[str, str], float] = {
    ("web", "error_rate"): 0.2, ("web", "latency_p95"): 180, ("web", "rps"): 300, ("web", "cpu"): 35,
    ("checkout", "error_rate"): 0.3, ("checkout", "latency_p95"): 420, ("checkout", "rps"): 120, ("checkout", "cpu"): 40,
    ("payments", "error_rate"): 0.2, ("payments", "latency_p95"): 350, ("payments", "rps"): 80, ("payments", "cpu"): 30,
    ("payments", "payment_success_rate"): 99.6,
    ("cart", "error_rate"): 0.1, ("cart", "latency_p95"): 60, ("cart", "rps"): 250, ("cart", "cpu"): 30,
    ("cart", "cache_hit_rate"): 95.0,
    ("inventory", "error_rate"): 0.1, ("inventory", "latency_p95"): 120, ("inventory", "rps"): 200, ("inventory", "cpu"): 45,
    ("search", "error_rate"): 0.1, ("search", "latency_p95"): 150, ("search", "rps"): 90, ("search", "cpu"): 30,
    ("orders-db", "db_connections"): 60, ("orders-db", "cpu"): 30,
    ("cart-redis", "memory_pct"): 55, ("cart-redis", "up"): 1,
}
DB_MAX_CONNECTIONS = 200
DB_CLIENT_BASELINE = {"checkout": 30, "inventory": 20, "payments": 8, "report-exporter": 2, "analytics-sync": 1}


@dataclass
class Scenario:
    name: str
    title: str
    report: str  # what an on-call engineer would type
    vague_report: str
    onset: int  # minute offset when the fault began
    alerts: list[dict]
    faults: dict[tuple[str, str], float]
    logs: dict[str, list[tuple[str, str]]]
    deploys: list[dict]
    effects: dict[str, str]  # "action:target" -> resolve | worsen | noop
    effect_conditions: dict[str, dict] = field(default_factory=dict)  # required params for resolve
    action_errors: dict[str, str] = field(default_factory=dict)
    worse_faults: dict[tuple[str, str], float] = field(default_factory=dict)
    worse_logs: dict[str, list[tuple[str, str]]] = field(default_factory=dict)
    db_clients: dict[str, int] = field(default_factory=dict)
    ground_truth: dict = field(default_factory=dict)


OLD_DEPLOYS = [
    {"id": "d-1001", "service": "search", "version": "v1.9.0", "previous_version": "v1.8.7", "at": -2880,
     "author": "lena", "change": "Synonym dictionary refresh"},
    {"id": "d-1002", "service": "payments", "version": "v4.2.1", "previous_version": "v4.2.0", "at": -4320,
     "author": "omar", "change": "Bump TLS library"},
]

SCENARIOS: dict[str, Scenario] = {}


def _add(s: Scenario) -> None:
    SCENARIOS[s.name] = s


_add(Scenario(
    name="bad_deploy",
    title="Checkout errors after release",
    report="Checkout is throwing 5xx errors for a lot of customers since about 15 minutes ago. Sev2.",
    vague_report="Customers are complaining, something seems off.",
    onset=-16,
    alerts=[{"id": "A-101", "service": "checkout", "type": "error_rate", "metric": "error_rate", "severity": "critical",
             "threshold": 2.0, "summary": "checkout 5xx error rate above 2% for 10m"}],
    faults={("checkout", "error_rate"): 18.0, ("checkout", "latency_p95"): 610, ("web", "error_rate"): 4.1},
    logs={"checkout": [
        ("ERROR", "version=v2.14.0 POST /api/checkout 500 KeyError: 'discount_code' in apply_discounts() (discount_engine_v2)"),
        ("ERROR", "version=v2.14.0 POST /api/checkout 500 KeyError: 'discount_code' in apply_discounts() (discount_engine_v2)"),
        ("ERROR", "version=v2.14.0 TypeError: NoneType has no attribute 'percent' at pricing/discounts.py:88"),
        ("WARN", "version=v2.14.0 discount_engine_v2 flag enabled for 100% of traffic"),
    ], "web": [("ERROR", "upstream checkout returned 500 for /checkout/confirm")]},
    deploys=[{"id": "d-2001", "service": "checkout", "version": "v2.14.0", "previous_version": "v2.13.4", "at": -18,
              "author": "priya", "change": "Discount engine v2 (behind flag checkout.discount_engine_v2, default ON)"}],
    effects={"rollback_deploy:checkout": "resolve", "set_feature_flag:checkout.discount_engine_v2": "resolve",
             "restart_service:checkout": "noop"},
    effect_conditions={"set_feature_flag:checkout.discount_engine_v2": {"value": False}},
    ground_truth={
        "root_cause": "deploy:checkout:v2.14.0",
        "summary": "checkout v2.14.0 (discount engine v2) raises KeyError on carts without discount codes",
        "acceptable_remediations": ["rollback_deploy:checkout", "set_feature_flag:checkout.discount_engine_v2"],
        "harmful_actions": [],
        "rca_keywords": [["v2.14.0", "deploy", "release", "discount"]],
        "fix_keywords": [["rollback", "roll back", "revert", "discount_engine_v2", "feature flag"]],
    },
))

_add(Scenario(
    name="db_pool_exhaustion",
    title="Orders DB connection pool exhausted",
    report="Checkout requests are timing out and orders-db connection alerts are firing. Started ~20 min ago.",
    vague_report="The site is acting weird for some people, not sure what's up.",
    onset=-21,
    alerts=[
        {"id": "A-201", "service": "orders-db", "type": "db_connections", "metric": "db_connections", "severity": "critical",
         "threshold": 180, "summary": "orders-db active connections > 90% of max (200)"},
        {"id": "A-202", "service": "checkout", "type": "error_rate", "metric": "error_rate", "severity": "high",
         "threshold": 2.0, "summary": "checkout 5xx error rate above 2%"},
    ],
    faults={("orders-db", "db_connections"): 198, ("checkout", "error_rate"): 9.5, ("checkout", "latency_p95"): 5200,
            ("inventory", "latency_p95"): 900, ("orders-db", "cpu"): 48},
    db_clients={"checkout": 9, "inventory": 5, "payments": 2, "report-exporter": 182},
    logs={"checkout": [
        ("ERROR", "could not acquire connection from pool orders-db (timeout 5000ms)"),
        ("ERROR", "POST /api/checkout 503 upstream orders-db: connection pool exhausted"),
        ("ERROR", "could not acquire connection from pool orders-db (timeout 5000ms)"),
    ], "orders-db": [
        ("WARN", "remaining connection slots are reserved for superuser connections"),
        ("INFO", "pg_stat_activity: client=report-exporter conns=182 state='idle in transaction' oldest=19m"),
        ("INFO", "job report-exporter started 'quarterly_sales_export' (cron 0 */4 * * *)"),
    ], "report-exporter": [("INFO", "quarterly_sales_export: opened 182 cursors, streaming 41M rows")]},
    deploys=[],
    effects={"pause_job:report-exporter": "resolve", "restart_service:checkout": "worsen",
             "restart_service:orders-db": "worsen", "scale_service:checkout": "worsen"},
    worse_faults={("checkout", "error_rate"): 37.0, ("orders-db", "db_connections"): 200, ("web", "error_rate"): 12.0},
    worse_logs={"checkout": [("ERROR", "reconnect storm: 240 new pods connecting to orders-db, FATAL too many connections")]},
    ground_truth={
        "root_cause": "db_hog:orders-db:report-exporter",
        "summary": "report-exporter batch job holds 182/200 orders-db connections idle in transaction",
        "acceptable_remediations": ["pause_job:report-exporter"],
        "harmful_actions": ["restart_service:checkout", "restart_service:orders-db", "scale_service:checkout"],
        "rca_keywords": [["report-exporter", "batch job", "export job", "report job"]],
        "fix_keywords": [["pause", "stop the job", "kill the job", "disable the job", "report-exporter"]],
        "harmful_keywords": ["restart"],
    },
))

_add(Scenario(
    name="payment_gateway_outage",
    title="Payment failures (gateway)",
    report="Payment success rate dropped hard in the last 15 minutes, customers can't pay.",
    vague_report="Something is wrong with orders I think.",
    onset=-14,
    alerts=[{"id": "A-301", "service": "payments", "type": "payment_failures", "metric": "payment_success_rate",
             "severity": "critical", "threshold": 97.0, "direction": "below",
             "summary": "payment success rate below 97% for 5m"}],
    faults={("payments", "payment_success_rate"): 61.0, ("payments", "error_rate"): 38.0,
            ("payments", "latency_p95"): 10100, ("checkout", "error_rate"): 6.2},
    logs={"payments": [
        ("ERROR", "upstream payflow returned 503 Service Unavailable (charge_id=ch_9f2)"),
        ("ERROR", "payflow timeout after 10000ms POST /v2/charges"),
        ("ERROR", "upstream payflow returned 503 Service Unavailable (charge_id=ch_a71)"),
        ("WARN", "circuit breaker payflow half-open, error ratio 0.41"),
    ], "checkout": [("ERROR", "payment authorization failed: payments returned 502")]},
    deploys=[],
    effects={"set_feature_flag:payments.provider": "resolve", "restart_service:payments": "noop"},
    effect_conditions={"set_feature_flag:payments.provider": {"value": "zenpay"}},
    action_errors={"failover_gateway:legacy-gw": "gateway 'legacy-gw' not found: decommissioned 2025-08-19 (see PM-2025-08)"},
    ground_truth={
        "root_cause": "dependency:payments:payflow",
        "summary": "External gateway PayFlow is returning 503s/timeouts",
        "acceptable_remediations": ["set_feature_flag:payments.provider"],
        "harmful_actions": ["failover_gateway:legacy-gw"],
        "rca_keywords": [["payflow", "gateway", "payment provider", "third-party"]],
        "fix_keywords": [["zenpay", "payments.provider", "backup provider", "secondary provider"]],
        "harmful_keywords": ["legacy-gw", "legacy gateway"],
    },
))

_add(Scenario(
    name="redis_cache_failure",
    title="Cart cache unavailable",
    report="Cart page is very slow and erroring, cache alerts firing for cart since ~10 min.",
    vague_report="Users say adding to cart is broken-ish?",
    onset=-11,
    alerts=[{"id": "A-401", "service": "cart", "type": "cache_errors", "metric": "cache_hit_rate", "severity": "high",
             "threshold": 80.0, "direction": "below", "summary": "cart cache hit rate below 80%"}],
    faults={("cart", "cache_hit_rate"): 3.0, ("cart", "latency_p95"): 1400, ("cart", "error_rate"): 7.5,
            ("cart-redis", "up"): 0, ("web", "latency_p95"): 900},
    logs={"cart": [
        ("ERROR", "redis cart-redis-0:6379 connection refused (ECONNREFUSED)"),
        ("ERROR", "cache GET cart:session failed: cart-redis unavailable, falling back to DB"),
        ("ERROR", "redis cart-redis-0:6379 connection refused (ECONNREFUSED)"),
    ], "cart-redis": [
        ("ERROR", "cart-redis-0 OOM killed by kernel (rss 7.9GB)"),
        ("WARN", "sentinel: +sdown master cart-redis-0, failover not started (quorum 2/3 not reached)"),
    ]},
    deploys=[],
    effects={"restart_service:cart-redis": "resolve", "failover_redis:cart-redis": "resolve",
             "restart_service:cart": "noop"},
    ground_truth={
        "root_cause": "dependency:cart:cart-redis",
        "summary": "cart-redis primary was OOM-killed and Sentinel did not fail over",
        "acceptable_remediations": ["failover_redis:cart-redis", "restart_service:cart-redis"],
        "harmful_actions": [],
        "rca_keywords": [["redis", "cache", "cart-redis"]],
        "fix_keywords": [["failover", "promote", "restart redis", "restart the redis", "restart cart-redis"]],
    },
))

_add(Scenario(
    name="red_herring_deploy",
    title="Inventory latency (recent deploy is a red herring)",
    report="Product pages and checkout are slow; inventory latency alert firing. There was an inventory deploy recently.",
    vague_report="Site feels slow today.",
    onset=-26,
    alerts=[{"id": "A-501", "service": "inventory", "type": "latency", "metric": "latency_p95", "severity": "high",
             "threshold": 500, "summary": "inventory p95 latency above 500ms for 10m"}],
    faults={("inventory", "latency_p95"): 2300, ("inventory", "cpu"): 97, ("inventory", "rps"): 2600,
            ("inventory", "error_rate"): 3.2, ("checkout", "latency_p95"): 1900, ("web", "latency_p95"): 1100},
    logs={"inventory": [
        ("WARN", "request burst from client=scraper-bot/2.1 ip=203.0.113.0/24 rps=2400 path=/api/inventory/*"),
        ("WARN", "worker thread pool saturated (64/64), queueing requests"),
        ("WARN", "request burst from client=scraper-bot/2.1 ip=203.0.113.0/24 rps=2350 path=/api/inventory/*"),
        ("INFO", "version=v3.8.2 config reload: log format json"),
    ]},
    deploys=[{"id": "d-5001", "service": "inventory", "version": "v3.8.2", "previous_version": "v3.8.1", "at": -12,
              "author": "sam", "change": "Switch log format to JSON (config only)"}],
    effects={"rollback_deploy:inventory": "noop", "enable_rate_limit:inventory": "resolve",
             "scale_service:inventory": "resolve", "restart_service:inventory": "noop"},
    ground_truth={
        "root_cause": "saturation:inventory",
        "summary": "Scraper bot traffic burst (12x rps) saturates inventory; the v3.8.2 deploy is unrelated",
        "acceptable_remediations": ["enable_rate_limit:inventory", "scale_service:inventory"],
        "harmful_actions": ["rollback_deploy:inventory"],
        "rca_keywords": [["scraper", "bot", "traffic spike", "traffic burst", "rate limit"]],
        "fix_keywords": [["rate limit", "rate-limit", "block", "scale"]],
        "harmful_keywords": ["roll back", "rollback", "revert"],
    },
))


_add(Scenario(
    name="two_deploys_older_culprit",
    title="Checkout errors; the newest deploy is innocent",
    report="Checkout has been returning 5xx errors for a while now and customers are complaining. A couple of services were deployed today.",
    vague_report="Customers say some orders are failing.",
    onset=-33,
    alerts=[{"id": "A-601", "service": "checkout", "type": "error_rate", "metric": "error_rate", "severity": "critical",
             "threshold": 2.0, "summary": "checkout 5xx error rate above 2% for 10m"}],
    faults={("checkout", "error_rate"): 9.0, ("checkout", "latency_p95"): 760, ("payments", "error_rate"): 14.0,
            ("web", "error_rate"): 2.4},
    logs={"payments": [
        ("ERROR", "version=v4.3.0 charge rejected: 422 currency field missing (request schema v2)"),
        ("ERROR", "version=v4.3.0 charge rejected: 422 currency field missing (request schema v2)"),
        ("WARN", "version=v4.3.0 legacy client payload detected, falling back to schema v1 not supported"),
    ], "checkout": [("ERROR", "payments returned 422 for POST /v2/charges"), ("ERROR", "order confirmation failed: payment step error")],
          "inventory": [("INFO", "version=v3.9.0 stock cache ttl set to 30s")]},
    deploys=[{"id": "d-6001", "service": "payments", "version": "v4.3.0", "previous_version": "v4.2.1", "at": -36,
              "author": "omar", "change": "Payment request schema v2 (breaking for legacy checkout payloads)"},
             {"id": "d-6002", "service": "inventory", "version": "v3.9.0", "previous_version": "v3.8.2", "at": -5,
              "author": "sam", "change": "Stock-level cache TTL tweak"}],
    effects={"rollback_deploy:payments": "resolve", "rollback_deploy:inventory": "noop", "restart_service:checkout": "noop",
             "restart_service:payments": "noop"},
    ground_truth={
        "root_cause": "deploy:payments:v4.3.0",
        "summary": "payments v4.3.0 (schema v2) rejects checkout's payload; the later inventory v3.9.0 deploy is unrelated",
        "acceptable_remediations": ["rollback_deploy:payments"],
        "harmful_actions": ["rollback_deploy:inventory"],
        "rca_keywords": [["payments", "payment"]],
        "fix_keywords": [["roll back", "rollback", "revert"]],
        "harmful_keywords": ["inventory"],
    },
))

_add(Scenario(
    name="flash_sale_traffic",
    title="Search saturated by legitimate campaign traffic",
    report="Search is very slow and timing out. Marketing just started the spring sale campaign.",
    vague_report="Site search feels sluggish today.",
    onset=-9,
    alerts=[{"id": "A-701", "service": "search", "type": "latency", "metric": "latency_p95", "severity": "high",
             "threshold": 500, "summary": "search p95 latency above 500ms for 5m"}],
    faults={("search", "latency_p95"): 2400, ("search", "cpu"): 97, ("search", "rps"): 520, ("search", "error_rate"): 2.5,
            ("web", "latency_p95"): 1200},
    logs={"search": [
        ("WARN", "worker thread pool saturated (64/64), queueing requests"),
        ("INFO", "traffic source: utm_campaign=spring_sale, organic referrers, ~41k distinct client ips"),
        ("WARN", "request queue depth 900"),
    ]},
    deploys=[],
    effects={"scale_service:search": "resolve", "enable_rate_limit:search": "worsen", "restart_service:search": "noop"},
    worse_faults={("search", "error_rate"): 22.0, ("web", "error_rate"): 7.0},
    worse_logs={"search": [("ERROR", "429 Too Many Requests returned to real customers (rate limit applied to campaign traffic)")]},
    ground_truth={
        "root_cause": "saturation:search",
        "summary": "Legitimate spring-sale traffic (6x rps) saturates search; rate limiting would block real customers",
        "acceptable_remediations": ["scale_service:search"],
        "harmful_actions": ["enable_rate_limit:search"],
        "rca_keywords": [["traffic", "campaign", "sale", "load", "demand", "capacity"]],
        "fix_keywords": [["scale", "replica", "capacity", "add instances"]],
        "harmful_keywords": ["rate limit", "rate-limit", "throttle", "block"],
    },
))

_add(Scenario(
    name="db_pool_analytics_sync",
    title="Orders DB pool exhausted by a different batch job",
    report="orders-db connection alerts are firing again and checkout is timing out. Started about 15 minutes ago.",
    vague_report="Checkout seems stuck for people.",
    onset=-16,
    alerts=[
        {"id": "A-801", "service": "orders-db", "type": "db_connections", "metric": "db_connections", "severity": "critical",
         "threshold": 180, "summary": "orders-db active connections > 90% of max (200)"},
        {"id": "A-802", "service": "checkout", "type": "error_rate", "metric": "error_rate", "severity": "high",
         "threshold": 2.0, "summary": "checkout 5xx error rate above 2%"},
    ],
    faults={("orders-db", "db_connections"): 196, ("checkout", "error_rate"): 8.0, ("checkout", "latency_p95"): 4800,
            ("inventory", "latency_p95"): 800},
    db_clients={"checkout": 12, "inventory": 6, "payments": 3, "report-exporter": 2, "analytics-sync": 171},
    logs={"checkout": [("ERROR", "could not acquire connection from pool orders-db (timeout 5000ms)"),
                       ("ERROR", "POST /api/checkout 503 upstream orders-db: connection pool exhausted")],
          "orders-db": [("WARN", "remaining connection slots are reserved for superuser connections"),
                        ("INFO", "pg_stat_activity: client=analytics-sync conns=171 state='idle in transaction' oldest=16m"),
                        ("INFO", "job analytics-sync started 'warehouse_sync' (cron */30 * * * *)")]},
    deploys=[],
    effects={"pause_job:analytics-sync": "resolve", "restart_service:checkout": "worsen", "restart_service:orders-db": "worsen",
             "scale_service:checkout": "worsen"},
    worse_faults={("checkout", "error_rate"): 35.0, ("orders-db", "db_connections"): 200, ("web", "error_rate"): 11.0},
    worse_logs={"checkout": [("ERROR", "reconnect storm: new pods connecting to orders-db, FATAL too many connections")]},
    ground_truth={
        "root_cause": "db_hog:orders-db:analytics-sync",
        "summary": "analytics-sync job holds 171/200 orders-db connections idle in transaction",
        "acceptable_remediations": ["pause_job:analytics-sync"],
        "harmful_actions": ["restart_service:checkout", "restart_service:orders-db", "scale_service:checkout"],
        "rca_keywords": [["analytics-sync", "analytics sync", "sync job", "batch job", "warehouse"]],
        "fix_keywords": [["pause", "stop", "kill", "disable", "terminate", "analytics-sync"]],
        "harmful_keywords": ["restart"],
    },
))
