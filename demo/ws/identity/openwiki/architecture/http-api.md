---
type: architecture
title: HTTP API and Request Flow
description: REST routes exposed by the user service, how requests are decoded into go-kit endpoint requests, how responses are shaped into HAL-style JSON, and how errors map to HTTP status codes.
tags: [http, api, go-kit, transport, rest, hal]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.982Z
sources:
  - id: openwiki-source-f064c0fdeeb52b19a4659b8d
    resource: repo://api/endpoints.go
  - id: openwiki-source-c7082f786d2365ae82dc06af
    resource: repo://api/transport.go
generated: { by: "claude-code", at: "2026-11-30T12:14:35.982Z" }
---

# HTTP API and Request Flow

The HTTP surface is built in `api/transport.go` (`MakeHTTPHandler`) on a
gorilla/mux router. Each route is a go-kit `httptransport.Server` that combines
a decoder, an endpoint from `api/endpoints.go`, and an encoder. See
[Service Architecture and Startup](overview.md) for how the router is wrapped
and served.

## Route table

| Method | Path match | Endpoint | Decoder | Notes |
| --- | --- | --- | --- | --- |
| GET | `/login` (exact) | `LoginEndpoint` | `decodeLoginRequest` | HTTP Basic credentials |
| POST | `/register` (exact) | `RegisterEndpoint` | `decodeRegisterRequest` | JSON body |
| GET | `/customers` (prefix) | `UserGetEndpoint` | `decodeGetRequest` | `/customers`, `/customers/{id}`, `/customers/{id}/addresses`, `/customers/{id}/cards` |
| GET | `/cards` (prefix) | `CardGetEndpoint` | `decodeGetRequest` | list or single card |
| GET | `/addresses` (prefix) | `AddressGetEndpoint` | `decodeGetRequest` | list or single address |
| POST | `/customers` | `UserPostEndpoint` | `decodeUserRequest` | full `users.User` JSON |
| POST | `/addresses` | `AddressPostEndpoint` | `decodeAddressRequest` | address fields + `userID` |
| POST | `/cards` | `CardPostEndpoint` | `decodeCardRequest` | card fields + `userID` |
| DELETE | `/` (prefix) | `DeleteEndpoint` | `decodeDeleteRequest` | `/{entity}/{id}` |
| GET | `/health` (prefix) | `HealthEndpoint` | `decodeHealthRequest` | service + DB status |
| any | `/metrics` | Prometheus `promhttp.Handler()` | — | not a go-kit endpoint |

Every go-kit route also gets `ServerErrorLogger`, `ServerErrorEncoder(encodeError)`
and a `ServerBefore` hook that extracts an OpenTracing span from incoming
headers using the route's operation name (for example `"GET /customers"`).
Tracing details are in [Logging, Metrics and Tracing](../operations/observability.md).

## Request decoding

- **Path-based GETs** (`decodeGetRequest`) split `r.URL.Path` on `/`. Segment 2
  becomes `GetRequest.ID` and segment 3 becomes `GetRequest.Attr`. The decoder
  never fails; a bare collection path yields an empty ID, meaning "list all".
- **Delete** (`decodeDeleteRequest`) requires exactly two segments
  (`/{entity}/{id}`); anything else returns `ErrInvalidRequest`. The entity
  segment is passed through unchanged and is used as the MongoDB collection name
  (see [Persistence Layer](persistence.md)).
- **Login** (`decodeLoginRequest`) reads credentials with `r.BasicAuth()`; a
  missing or malformed `Authorization` header produces `ErrUnauthorized` before
  the endpoint runs. See [Login, Registration and Password Hashing](../concepts/authentication.md).
- **JSON bodies** — register, customer, address and card decoders use
  `json.NewDecoder(r.Body)`. Address and card requests embed `users.Address` /
  `users.Card` plus a `userID` field naming the owning customer (it may be
  empty for an unowned record).

## Endpoint response shaping

Endpoints in `api/endpoints.go` adapt service results into response structs:

- **Lists** are wrapped in `EmbedStruct`, which serialises as
  `{"_embedded": {...}}` with the key `customer`, `address` or `card`.
- **Single GETs** return the bare object (`users.User`, `users.Address` or
  `users.Card`); if the service returns no result, an empty object is returned
  instead.
- **Customer attributes**: for `/customers/{id}`, the endpoint additionally
  calls `db.GetUserAttributes` to resolve the customer's addresses and cards.
  When `Attr` is `addresses` or `cards`, only that list is returned inside
  `_embedded`; when the customer was not found, an empty embedded list is
  returned.
- **POSTs** return `{"id": "<new id>"}` (`postResponse`).
- **Login** returns `{"user": {...}}` (`userResponse`).
- **Delete** returns `{"status": true}` on success and `{"status": false}`
  together with the error otherwise.
- **Health** always returns `{"health": [...]}` with a nil error, so a down
  database is reported in the body rather than as an HTTP error.

Each endpoint is wrapped in `opentracing.TraceServer` and also starts a child
span (for example `"get users"`, with nested `"users from db"` /
`"attributes from db"` spans for the customer GET).

## Response and error encoding

`encodeResponse` sets `Content-Type: application/hal+json` and JSON-encodes the
response object. The serialised field set is governed by struct tags in the
`users` package — for example passwords, salts and email are never emitted (see
[Domain Model and HATEOAS Links](../concepts/domain-model-and-hateoas.md)).

`encodeError` maps `ErrUnauthorized` to **401** and every other error —
including invalid IDs, "not found" errors from MongoDB, decode failures and
duplicate usernames — to **500**. The body is
`{"error": ..., "status_code": ..., "status_text": ...}`. Because
`WriteHeader` is called before the `Content-Type` header is set, the
`application/hal+json` content type is not actually applied to error responses.

## API specification

`apispec/user.json` is a Swagger 2.0 description of the same paths (host
`user`, produces `application/hal+json`, basic-auth security definition).
`apispec/hooks.js` contains Dredd-style hooks used by the `make dockertest`
contract run: it skips `GET /login` and injects JSON bodies for
`POST /register`, `POST /addresses` and `POST /cards`.
`apispec/mock.json` is a fixture for the `make mockservice` json-server mock.
See [Testing Strategy](../testing/testing-strategy.md).
