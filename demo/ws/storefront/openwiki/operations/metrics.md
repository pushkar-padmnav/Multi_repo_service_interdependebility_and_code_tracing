---
type: operations
title: Prometheus metrics
description: The prom-client request-duration histogram recorded by the front-end, which requests it covers and how labels are normalised, and the /metrics scrape endpoint.
tags: [operations, observability, prometheus, metrics]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:36.868Z
sources:
  - id: openwiki-source-957d243bc9635b09f313d5be
    resource: repo://api/metrics/index.js
  - id: openwiki-source-c6ca9bf34f466f7e7e626c95
    resource: repo://server.js
generated: { by: "claude-code", at: "2026-11-30T12:14:36.868Z" }
---

# Prometheus metrics

`api/metrics/index.js` is an Express sub-app mounted early in the pipeline (right
after `rewriteSlash`, before static files and sessions — see
[server composition](../architecture/server-composition.md)). It provides both the
instrumentation middleware and the scrape endpoint.

## Instrumentation

- One metric is defined: a `prom-client` **Histogram**
  `http_request_duration_seconds` with labels
  `service`, `method`, `path`, `status_code` (default buckets).
- For every request the middleware records `process.hrtime()` and hooks the
  response `finish` event.
- On finish it takes the **first path segment** of `request.path` and records an
  observation only if that segment is one of `basket`, `inventory`, `orders` or
  `user`. The `path` label is that segment, not the full URL, so ids and query
  strings never create new label values (bounded cardinality).
- Labels are `service="front-end"`, the lower-cased HTTP method, the segment and the
  final status code. Duration is in seconds from the hrtime difference.

Consequences of the allow-list:

- Static file requests are not observed.
- Most user-service routes (`/login`, `/register`, `/customers`, `/cards`,
  `/addresses`, `/card`, `/address`) and `/tags` are **not** recorded, because their
  first segment is not in the list; `user` itself is not a route prefix in this app.
- `/metrics` is never recorded (also explicitly excluded in `observe`).

## Scrape endpoint

`GET /metrics` returns `client.register.metrics()` as `text/plain` — the default
prom-client registry in Prometheus exposition format. It requires no
authentication. In container deployments Prometheus scrapes it on the app port
(`8079` by default, see [build and deploy](./build-and-deploy.md)).

## Extending

To time another route family, add its first path segment to the `apiRoutes` array.
New metrics can be registered with `prom-client` anywhere in the process; they are
exposed automatically through the default registry.
