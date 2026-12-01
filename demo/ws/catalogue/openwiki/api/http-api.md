---
type: api-reference
title: HTTP API Reference
description: REST endpoints exposed by the catalogue service (list, count, get, tags, health, images, metrics), their query parameters and defaults, JSON response shapes, error encoding, and the Swagger spec used for contract tests.
tags: [api, http, rest, go-kit, swagger]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:32:57.290Z
sources:
  - id: openwiki-source-edfdcee28d1b62f360374477
    resource: repo://api-spec/catalogue.json
  - id: openwiki-source-7ee55b5944ae99b39712fb2f
    resource: repo://endpoints.go
  - id: openwiki-source-582b7d514f988de607620090
    resource: repo://service_test.go
  - id: openwiki-source-7c1503621226f87f62b74fe2
    resource: repo://service.go
  - id: openwiki-source-7a406599a09e47d28454bb44
    resource: repo://transport.go
generated: { by: "claude-code", at: "2026-12-01T12:32:57.290Z" }
---

# HTTP API Reference

The catalogue service exposes a small, read-only REST API over HTTP. Routes are
registered with a gorilla/mux router in `MakeHTTPHandler` (`transport.go`); each
business route is a go-kit `httptransport.Server` wrapping a traced endpoint
(`endpoints.go`) behind a per-route circuit breaker. See
[Service Architecture and Request Flow](../architecture/service-layers.md) for
how the layers fit together.

All routes are `GET` only. There is no authentication.

## Route summary

| Route | Service method | Response body |
| --- | --- | --- |
| `GET /catalogue` | `List` | bare JSON array of sock objects |
| `GET /catalogue/size` | `Count` | `{"size": n, "err": null}` |
| `GET /catalogue/{id}` | `Get` | single sock object |
| `GET /tags` | `Tags` | `{"tags": [...], "err": null}` |
| `GET /health` (path prefix) | `Health` | `{"health": [...]}` |
| `GET /catalogue/images/...` | static file server | image bytes |
| `/metrics` | Prometheus handler | Prometheus text format |

Note that `/catalogue/size` is registered before `/catalogue/{id}`, so the literal
path `size` is never treated as a sock ID.

## `GET /catalogue` — list socks

Query parameters are decoded by `decodeListRequest`:

| Parameter | Default | Meaning |
| --- | --- | --- |
| `tags` | none (no filter) | Comma-separated tag names, e.g. `tags=blue,geek`. A sock matches if it has **any** of the tags. |
| `sort` | `id` | Lower-cased and passed to the service as the order. Because the service binds it as a SQL parameter (`ORDER BY ?`), it does not actually change the row order — see [Catalogue Database and Query Behavior](../data/catalogue-database.md). |
| `page` | `1` | 1-indexed page number. |
| `size` | `10` | Page size. |

Non-numeric `page`/`size` values are silently parsed as `0` (the `strconv.Atoi`
error is ignored), and a page number or size of `0` yields an empty array rather
than an error. A page beyond the end of the data also yields an empty array.

The response is the sock slice encoded directly as a JSON array —
`encodeListResponse` deliberately strips the `listResponse` wrapper because
clients expect a bare array.

### Sock JSON shape

Each sock is serialized from the `Sock` struct in `service.go`:

```json
{
  "id": "a0a4f044-b040-410d-8ead-4de0446aec7e",
  "name": "Nerd leg",
  "description": "For all those leg lovers out there. ...",
  "imageUrl": ["/catalogue/images/bit_of_leg_1.jpeg", "/catalogue/images/bit_of_leg_2.jpeg"],
  "price": 7.99,
  "count": 115,
  "tag": ["blue", "skin"]
}
```

`imageUrl` is always a two-element array built from the `image_url_1` and
`image_url_2` columns, and `tag` (singular) is the sock's tag names. The internal
DB-only fields (`ImageURL_1`, `ImageURL_2`, `TagString`) are tagged `json:"-"`
and never appear in responses.

## `GET /catalogue/size` — count socks

Accepts the same `tags` parameter as the list route. The body is the
`countResponse` struct, whose count field is serialized as `size` "to match
original" clients: `{"size": 9, "err": null}`. Count uses
`COUNT(DISTINCT sock.sock_id)` so a sock matching several requested tags is
counted once.

## `GET /catalogue/{id}` — get one sock

The `{id}` path variable is passed to `Service.Get`. On success the body is the
bare sock object (same shape as a list element). If the sock does not exist the
service returns `ErrNotFound`, which the error encoder maps to HTTP 404.

## `GET /tags` — list tag names

Returns every row of the `tag` table: `{"tags": ["brown", "geek", ...], "err": null}`.
Tags are not de-duplicated or filtered by whether any sock uses them.

## `GET /health`

Registered with `PathPrefix("/health")`, so any path starting with `/health`
matches. `Service.Health` never returns an error: it always reports two entries,
one for the application and one for the database:

```json
{"health": [
  {"service": "catalogue", "status": "OK", "time": "..."},
  {"service": "catalogue-db", "status": "OK", "time": "..."}
]}
```

The `catalogue-db` status becomes `"err"` when `db.Ping()` fails, but the HTTP
status is still 200. Health checkers must inspect the body, not just the status
code.

## Static images — `/catalogue/images/`

Requests under `/catalogue/images/` have that prefix stripped and are served by
`http.FileServer` from the directory given by the `-images` flag (default
`./images/`; `/images/` inside the Docker image). The `imageUrl` values stored in
the database are absolute paths under this prefix, so clients can fetch them
directly from the catalogue service.

## `/metrics`

`promhttp.Handler()` is mounted at `/metrics` (any method). The main binary also
wraps the whole router with weaveworks `middleware.Instrument`, recording the
`http_request_duration_seconds` histogram. See
[Build, Deployment, and Observability](../operations/build-deploy-observability.md).

## Errors

Every go-kit server shares `ServerErrorEncoder(encodeError)`. Whenever an
endpoint returns a non-nil error, `encodeError` writes a JSON body:

```json
{"error": "not found", "status_code": 404, "status_text": "Not Found"}
```

Status mapping is minimal:

| Service error | HTTP status |
| --- | --- |
| `ErrNotFound` (`"not found"`) | 404 |
| anything else, e.g. `ErrDBConnection` (`"database connection error"`) | 500 |

Database failures in `List`, `Count`, and `Tags` surface as
`ErrDBConnection` → 500. `Get` maps *every* database error (including real
connectivity problems) to `ErrNotFound` → 404.

`encodeError` calls `WriteHeader` before setting the `Content-Type` header, so
the explicit JSON content type is not reliably applied to error responses.

Because the endpoints return the error both inside the response struct and as
the endpoint's error value, go-kit routes failed calls to `encodeError`; the
special-case branch in `encodeGetResponse` that checks `resp.Err` is effectively
a fallback.

Each route is also wrapped in a `sony/gobreaker` circuit breaker (named `List`,
`Count`, `Get`, `Tags`, `Health`, 30 s open-state timeout with default trip
settings). When a breaker is open, requests fail fast with the breaker's error,
encoded as a 500.

## API specification and contract tests

`api-spec/catalogue.json` is a Swagger 2.0 description of `/catalogue`,
`/catalogue/{id}`, `/catalogue/size`, and `/tags` (it does not describe
`/health`, images, or metrics). The container test suite runs Dredd against a
live container using this spec plus `api-spec/hooks.js`, which creates and seeds
the database tables before each transaction and drops them afterwards. The
`x-example` ID `a0a4f044-b040-410d-8ead-4de0446aec7e` in the spec matches a sock
seeded by the hooks. See [Testing Strategy](../testing/testing-strategy.md).
