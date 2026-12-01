---
type: operations
title: Prometheus metrics
description: The prom-client request-duration histogram recorded by the front-end, which requests it covers, its label scheme, and the /metrics scrape endpoint.
tags: [metrics, prometheus, observability, monitoring]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:33:13.254Z
sources:
  - id: openwiki-source-957d243bc9635b09f313d5be
    resource: repo://api/metrics/index.js
  - id: openwiki-source-c6ca9bf34f466f7e7e626c95
    resource: repo://server.js
generated: { by: "claude-code", at: "2026-12-01T12:33:13.254Z" }
---

# Prometheus metrics

`api/metrics/index.js` is an Express sub-app mounted second in the
pipeline, right after `rewriteSlash` and before static files and sessions
(see [Server architecture](../architecture/overview.md)). It provides both
the instrumentation middleware and the scrape endpoint.

## What is recorded

One `prom-client` histogram:

```
http_request_duration_seconds{service, method, path, status_code}
```

For every request the middleware captures `process.hrtime()` at entry and
observes the elapsed seconds on the response `finish` event. Only API
traffic is recorded: the first path segment must be one of `cart`,
`catalogue`, `orders` or `user`. Requests for static files, `/metrics`,
and other API paths (e.g. `/login`, `/register`, `/customers`, `/tags`,
`/card`, `/address`) are **not** recorded.

Labels:

- `service` — always `front-end`.
- `method` — lower-cased HTTP method.
- `path` — the first path segment only (e.g. `cart`), so ids and query
  strings never create high-cardinality series.
- `status_code` — the final response status.

Because it measures at `finish` and is mounted early, the duration includes
all downstream middleware and backend calls.

## Scrape endpoint

`GET /metrics` returns `client.register.metrics()` as `text/plain`, which
includes the histogram above plus whatever the default registry contains.
The endpoint is unauthenticated; restrict it at the network level if needed.

## Extending

Add new metrics to the `metric` object in `api/metrics/index.js`; they are
registered in the global default registry and exposed automatically. To
instrument another top-level route, add its first segment to `apiRoutes`.
