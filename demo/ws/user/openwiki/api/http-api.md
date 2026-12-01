---
type: api-reference
title: HTTP API
description: REST/HAL routes exposed by the user service (login, register, customers, addresses, cards, delete, health, metrics), how requests are decoded from paths and bodies, the JSON response shapes, and how errors map to HTTP status codes.
tags: [api, http, rest, hal, go-kit, swagger]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:26:31.481Z
sources:
  - id: openwiki-source-f064c0fdeeb52b19a4659b8d
    resource: repo://api/endpoints.go
  - id: openwiki-source-c7082f786d2365ae82dc06af
    resource: repo://api/transport.go
  - id: openwiki-source-dcdba712279d44513584a9f1
    resource: repo://apispec/hooks.js
generated: { by: "claude-code", at: "2026-12-01T12:26:31.481Z" }
---

# HTTP API

The service exposes a small REST-ish API built with go-kit's HTTP transport and a
`gorilla/mux` router. Everything is mounted in `MakeHTTPHandler` in
`api/transport.go`; each route pairs a decoder, a traced endpoint from
`api/endpoints.go` (see [Service Layering](../architecture/service-layering.md)),
and a JSON encoder.

## Route table

| Method | Path | Matching | Endpoint | Request decoding |
| --- | --- | --- | --- | --- |
| GET | `/login` | exact | `LoginEndpoint` | HTTP Basic Auth header |
| POST | `/register` | exact | `RegisterEndpoint` | JSON body `{username,password,email,firstName,lastName}` |
| GET | `/customers[/{id}[/{attr}]]` | prefix | `UserGetEndpoint` | path segments |
| GET | `/cards[/{id}]` | prefix | `CardGetEndpoint` | path segments |
| GET | `/addresses[/{id}]` | prefix | `AddressGetEndpoint` | path segments |
| POST | `/customers` | exact | `UserPostEndpoint` | JSON body decoded into `users.User` |
| POST | `/addresses` | exact | `AddressPostEndpoint` | JSON address fields plus `userID` |
| POST | `/cards` | exact | `CardPostEndpoint` | JSON card fields plus `userID` |
| DELETE | `/{entity}/{id}` | prefix `/` | `DeleteEndpoint` | path segments |
| GET | `/health` | prefix | `HealthEndpoint` | none |
| any | `/metrics` | exact | Prometheus `promhttp.Handler()` | — |

## Request decoding

- **Login** reads credentials only from the `Authorization: Basic` header
  (`r.BasicAuth()`). A missing/invalid header fails decoding with
  `ErrUnauthorized`, which the error encoder turns into HTTP 401.
- **GET collection/item routes** share `decodeGetRequest`, which splits the URL
  path on `/`: segment 2 becomes `ID` and segment 3 becomes `Attr`. So
  `/customers` lists all, `/customers/<id>` fetches one, and
  `/customers/<id>/cards` or `/customers/<id>/addresses` return that customer's
  attributes. This decoder never returns an error.
- **DELETE** uses `decodeDeleteRequest`, which requires exactly two path
  segments (`/<entity>/<id>`); anything else yields `ErrInvalidRequest` (HTTP 500).
  The entity segment is passed straight through to the storage layer, which uses
  it as the MongoDB collection name (`customers`, `addresses`, `cards`) — see
  [Database and MongoDB](../persistence/database-and-mongodb.md).
- **POST bodies** are decoded with `encoding/json`; a malformed body is a
  decode error (HTTP 500). For `POST /addresses` and `POST /cards` the address
  or card fields are embedded at the top level next to `userID`; an empty
  `userID` stores an unattached address/card.

## Response shapes

All successful responses are JSON with `Content-Type: application/hal+json`
(`encodeResponse`). Shapes depend on the endpoint:

- `GET /login` → `{"user": {...}}` (the user with addresses/cards loaded and card
  numbers masked).
- `POST /register`, `POST /customers`, `POST /addresses`, `POST /cards` →
  `{"id": "<new id>"}`.
- List requests (no ID) wrap results in an `_embedded` envelope via
  `EmbedStruct`: `{"_embedded": {"customer": [...]}}`, `{"_embedded":
  {"address": [...]}}` or `{"_embedded": {"card": [...]}}`.
- Single-item requests return the bare object (user, address or card).
- `GET /customers/{id}/addresses|cards` returns
  `{"_embedded": {"address"|"card": [...]}}`, using an empty array when the
  user lookup returned nothing.
- `DELETE` → `{"status": true|false}`.
- `GET /health` → `{"health": [{"service":"user","status":"OK","time":...},
  {"service":"user-db","status":"OK"|"err","time":...}]}`. The health
  endpoint itself never returns an error; database failure only changes the
  `user-db` status.

Every returned entity carries HAL `_links` (`self` plus entity-specific links),
built by the `users` package from the `-link-domain`/`HATEAOS` setting; see
[Accounts and Data Model](../domain/accounts-and-data-model.md). Sensitive user
fields (`password`, `salt`, `email`) are excluded from JSON by struct tags.

## Error encoding

`encodeError` maps `ErrUnauthorized` to **401** and every other error
(including "not found" from MongoDB, invalid ObjectId hex, and decode errors)
to **500**. The body is `{"error": ..., "status_code": ..., "status_text": ...}`.
Note that the handler calls `WriteHeader` before setting `Content-Type`, so the
`application/hal+json` header is not actually applied to error responses.

Because GET single-item endpoints forward the storage error alongside the
(empty) object, a lookup for a missing or malformed ID surfaces as a 500 rather
than a 404.

## API specification and contract tests

- `apispec/user.json` is a Swagger 2.0 description of the API (host `user`,
  produces `application/hal+json`, basic auth security definition) covering
  `/login`, `/register`, `/customers`, `/customers/{id}`,
  `/customers/{id}/cards`, `/customers/{id}/addresses`, `/cards`,
  `/cards/{id}`, `/addresses` and `/addresses/{id}`. Delete and health routes
  are not described there.
- `apispec/hooks.js` contains Dredd-style hooks used by `make dockertest`: it
  skips the `/login` transaction and injects JSON bodies for `/register`,
  `/addresses` and `/cards` POSTs.
- `apispec/mock.json` is a `json-server` fixture (`make mockservice`) with one
  customer, card and address for consumers that want a mock.

See [Testing Strategy](../testing/test-strategy.md) for how these are run.
