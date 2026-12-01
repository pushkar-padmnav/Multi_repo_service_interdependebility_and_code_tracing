---
type: reference
title: HTTP API Reference
description: Routes, query parameters, defaults, response shapes, and status codes of the inventory service REST API, and how they relate to the Swagger contract in api-spec/inventory.json.
tags: [inventory, http, api, rest, swagger, reference]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.185Z
sources:
  - id: openwiki-source-ff790b2f9df81a61c422da46
    resource: repo://api-spec/inventory.json
  - id: openwiki-source-7ee55b5944ae99b39712fb2f
    resource: repo://endpoints.go
  - id: openwiki-source-7c1503621226f87f62b74fe2
    resource: repo://service.go
  - id: openwiki-source-7a406599a09e47d28454bb44
    resource: repo://transport.go
generated: { by: "claude-code", at: "2026-11-30T12:14:35.185Z" }
---

# HTTP API Reference

All routes are `GET`, registered in `transport.go` (`MakeHTTPHandler`). JSON
responses use `Content-Type: application/json; charset=utf-8`. For how requests
flow through circuit breakers and tracing, see
[Request Pipeline and Service Wiring](../architecture/request-pipeline.md); for
query semantics, see [Catalog Data Model and Queries](../architecture/catalog-queries.md).

## Lamp object

```json
{
  "id": "a0a4f044-b040-410d-8ead-4de0446aec7e",
  "name": "Nerd leg",
  "description": "...",
  "imageUrl": ["/inventory/images/bit_of_leg_1.jpeg", "/inventory/images/bit_of_leg_2.jpeg"],
  "price": 7.99,
  "count": 115,
  "tag": ["blue", "skin"]
}
```

`imageUrl` always has two entries. Image URLs are server-relative paths served by
this same service under `/inventory/images/`.

## Routes

### `GET /inventory` — list lamps

| Query param | Default | Meaning |
| --- | --- | --- |
| `page` | `1` | 1-indexed page number |
| `size` | `10` | page size |
| `sort` | `id` | lowercased and passed to the service; does not currently change ordering |
| `tags` | none | comma-separated; returns lamps with **any** listed tag |

Response: a bare JSON array of lamp objects (not wrapped). Non-numeric `page` or
`size` parse to `0`, which yields an empty array. Pages beyond the end return
`[]`. When filtering by tags, each lamp's `tag` array lists only the matched tags.

### `GET /inventory/size` — count lamps

Query param `tags` (comma-separated, optional, same "any" semantics).
Response: `{"size": <int>, "err": null}`.

### `GET /inventory/{id}` — one lamp

Response: a bare lamp object. If the lamp is not found — or the database query
fails for any reason — the response is **404** with
`{"error": "not found", "status_code": 404, "status_text": "Not Found"}`.
`/inventory/size` is matched before this route, so `size` is never an ID.

### `GET /tags` — all tag names

Response: `{"tags": ["brown", "geek", ...], "err": null}`.

### `GET /health` — health check

Registered as a path prefix. Always 200:
`{"health": [{"service": "inventory", "status": "OK", "time": "..."}, {"service": "inventory-db", "status": "OK"|"err", "time": "..."}]}`.
See [Observability](../operations/observability.md).

### `GET /inventory/images/{file}` — static images

Served by `http.FileServer` from the `-images` directory (`/images/` in the
container image).

### `GET /metrics`

Prometheus exposition format.

## Errors

Any service error becomes a JSON body `{error, status_code, status_text}`.
`not found` maps to 404; everything else (e.g. `database connection error` from
List, Count, or Tags) maps to 500. A route's circuit breaker that has opened
after repeated failures rejects calls for 30 seconds, which also surfaces as a 500.

## Swagger contract (`api-spec/inventory.json`)

A Swagger 2.0 document (host `inventory`) describes `/inventory`,
`/inventory/{id}` (example ID `a0a4f044-b040-410d-8ead-4de0446aec7e`),
`/inventory/size` (requires `size`), and `/tags` (requires `tags`). Lamp
definitions require all seven lamp fields. `/health`, images, and `/metrics` are
not in the spec, and query parameters are not declared. The container test suite
validates the running service against this spec with Dredd; see
[Testing Strategy](../testing/test-strategy.md).
