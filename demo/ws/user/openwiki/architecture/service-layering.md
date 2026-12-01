---
type: architecture
title: Service Layering and Request Flow
description: How the user service is assembled from go-kit layers — Service interface and implementation, logging and instrumenting middlewares, traced endpoints, and the HTTP transport — and how main.go wires them, connects to the database, and shuts down.
tags: [architecture, go-kit, request-flow, startup, middleware]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:26:31.481Z
sources:
  - id: openwiki-source-f064c0fdeeb52b19a4659b8d
    resource: repo://api/endpoints.go
  - id: openwiki-source-6c1a5bd9d5bde0b45d127d6c
    resource: repo://api/service.go
  - id: openwiki-source-29b4b6da030f0cb9e2e31279
    resource: repo://main.go
generated: { by: "claude-code", at: "2026-12-01T12:26:31.481Z" }
---

# Service Layering and Request Flow

The user service is a single Go binary (`main.go`) following the standard
go-kit "service → endpoint → transport" layering. All business code lives in
the `api` package; data models live in `users`; storage is reached only through
the package-level facade in `db`.

```
HTTP request
  └─ weaveworks/common Instrument middleware (http_request_duration_seconds)
      └─ gorilla/mux router (api.MakeHTTPHandler)
          └─ go-kit httptransport.Server  (decode → endpoint → encode)
              └─ opentracing.TraceServer endpoint wrapper
                  └─ Make*Endpoint (per-operation span, request/response structs)
                      └─ instrumentingService  (Prometheus count + latency)
                          └─ loggingMiddleware (logfmt line per call)
                              └─ fixedService  (business logic)
                                  └─ db.* facade → db.DefaultDb (MongoDB)
```

## Layers

### Service (`api/service.go`)

`Service` is the transport-agnostic interface: `Login`, `Register`,
`GetUsers`, `PostUser`, `GetAddresses`, `PostAddress`, `GetCards`, `PostCard`,
`Delete` and `Health`. The only implementation is the stateless `fixedService`
(`NewFixedService`), which calls the `db` package functions directly — there is
no injected repository; the storage backend is the global `db.DefaultDb`.

Notable behavior:

- `Login` looks up the user by username, compares `sha1(salt + password)` with
  the stored hash, returns `ErrUnauthorized` on mismatch, then loads addresses
  and cards and masks card numbers.
- `Register` and `PostUser` both create a fresh salt and store the hashed
  password; `Register` builds the user from individual fields while `PostUser`
  accepts a full `users.User` (including nested addresses/cards).
- `Get*` methods treat an empty id as "list all" and otherwise fetch one item,
  always decorating results with HAL links.
- `Health` pings the database and reports two entries (`user`, `user-db`).

Details of hashing, masking and links are in
[Accounts and Data Model](../domain/accounts-and-data-model.md).

### Middlewares (`api/middlewares.go`)

`Middleware` is `func(Service) Service`. Two decorators exist:

- `LoggingMiddleware` logs method name, selected arguments (never passwords;
  card numbers are masked before logging) and elapsed time.
- `NewInstrumentingService` increments a request counter and observes latency
  per method label.

`main.go` composes them as `instrumenting(logging(fixedService))`, so
instrumentation is the outermost service layer.

### Endpoints (`api/endpoints.go`)

`MakeEndpoints` builds one go-kit endpoint per operation and wraps each with
`opentracing.TraceServer` using an operation name such as `"GET /customers"`.
Each endpoint also starts its own child span (e.g. `"get users"`) and some
start further sub-spans around service/DB calls. Endpoints own the request and
response structs and shape the output (for instance the customer endpoint
returns `_embedded` lists for collection reads and loads user attributes for
`/customers/{id}/addresses|cards`).

Note that the user GET endpoint calls `db.GetUserAttributes` directly rather
than going through the `Service`, so that DB access bypasses the logging and
instrumenting middlewares.

### Transport (`api/transport.go`)

`MakeHTTPHandler` mounts endpoints on a `gorilla/mux` router with request
decoders, a JSON/HAL encoder and an error encoder; see
[HTTP API](../api/http-api.md) for routes and error mapping.

## Startup sequence (`main.go`)

1. `init()` registers the `http_request_duration_seconds` histogram, defines the
   `-zipkin` (default `$ZIPKIN`) and `-port` (default `8084`) flags, and
   registers the MongoDB backend under the name `mongodb` via `db.Register`.
2. `main()` parses flags and creates a logfmt logger on stderr.
3. It discovers the host's outbound IP by "dialing" UDP `8.8.8.8:80` (no packets
   are sent); failure exits the process. The IP is used only in the Zipkin
   recorder's host:port label.
4. A tracer is created: `NoopTracer` when no Zipkin address is set, otherwise a
   Zipkin HTTP collector/tracer; it is installed as the global tracer.
5. **Database retry loop**: `db.Init()` is called until it succeeds. If no
   database is selected (`ErrNoDatabaseSelected`) the process exits fatally;
   any other error (e.g. MongoDB unreachable, unknown backend name) is logged and
   retried immediately with no backoff.
6. The service stack, endpoints and router are built, and the router is wrapped
   in the `weaveworks/common` instrumentation middleware.
7. `http.ListenAndServe(":<port>")` runs in a goroutine; a second goroutine
   waits for SIGINT/SIGTERM. The first value on the shared error channel is
   logged as `exit` and `main` returns — there is no graceful drain of
   in-flight requests.

## Extension seams

- New storage backends implement `db.Database` and are registered with
  `db.Register(name, impl)` in `main.init`; selection is by the `-database` flag
  / `USER_DATABASE` env (see
  [Database and MongoDB](../persistence/database-and-mongodb.md)).
- New cross-cutting behavior can be added as another `Middleware` wrapping
  `Service`; any new `Service` method must be implemented in `fixedService`
  and both middlewares.
- New routes require a `Make*Endpoint`, an entry in `Endpoints`/`MakeEndpoints`,
  and a decoder plus route in `MakeHTTPHandler`.

Observability details (metric names, spans, health) are on
[Observability](../operations/observability.md).
