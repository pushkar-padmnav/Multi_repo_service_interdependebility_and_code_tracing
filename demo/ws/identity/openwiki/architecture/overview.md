---
type: architecture
title: Service Architecture and Startup
description: How the user microservice is layered with go-kit (service, service middlewares, endpoints, HTTP transport, HTTP middleware), how main.go wires and starts it, and how the Go packages depend on one another.
tags: [architecture, go-kit, startup, layering]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.982Z
sources:
  - id: openwiki-source-6c1a5bd9d5bde0b45d127d6c
    resource: repo://api/service.go
  - id: openwiki-source-29b4b6da030f0cb9e2e31279
    resource: repo://main.go
generated: { by: "claude-code", at: "2026-11-30T12:14:35.982Z" }
---

# Service Architecture and Startup

The repository builds a single Go binary, the **user** microservice (Go import
path `github.com/microservices-demo/user`). It manages customer accounts,
their shipping addresses and payment cards, and authenticates logins for a
demo e-commerce system. It is organised as a classic go-kit service.

## Packages

| Package | Responsibility |
| --- | --- |
| `main` (`main.go`) | Flag parsing, logger/tracer/metrics setup, DB connection, wiring and HTTP server lifecycle |
| `api` | Business logic (`service.go`), service decorators (`middlewares.go`), go-kit endpoints (`endpoints.go`), HTTP transport (`transport.go`) |
| `db` | Backend-agnostic `Database` interface, a registry of named implementations, and package-level facade functions over the selected `DefaultDb` |
| `db/mongodb` | The only `Database` implementation, using `mgo.v2` |
| `users` | Domain types (`User`, `Address`, `Card`) and HATEOAS link generation |

Dependencies flow one way: `main` → `api` → `db` → `users`, with `db/mongodb`
implementing `db.Database` and registered by `main`. The `api` package calls the
`db` package-level functions directly rather than receiving a database through
its constructor, so the service has an implicit dependency on global DB state.

## Layering

```
HTTP request
  → commonMiddleware.Instrument (HTTP latency histogram)      main.go
  → gorilla/mux router + go-kit httptransport.Server          api/transport.go
      decode → endpoint (OpenTracing TraceServer + span)      api/endpoints.go
  → instrumentingService (Prometheus counter/summary)         api/middlewares.go
  → loggingMiddleware (logfmt)                                api/middlewares.go
  → fixedService (business logic)                             api/service.go
  → db facade → DefaultDb (mongodb.Mongo)                     db/, db/mongodb/
```

- **Service** (`api.Service`) defines ten operations: `Login`, `Register`,
  `GetUsers`, `PostUser`, `GetAddresses`, `PostAddress`, `GetCards`,
  `PostCard`, `Delete` and `Health`. `NewFixedService` returns the only
  implementation, a stateless `fixedService`.
- **Service middlewares** are `func(Service) Service` decorators. `main`
  applies logging first and instrumentation second, so instrumentation is the
  outermost service layer.
- **Endpoints** adapt each service method to `endpoint.Endpoint` and shape
  responses; **transport** maps routes to endpoints. See
  [HTTP API and Request Flow](http-api.md).

## Startup sequence (`main.go`)

1. `init()` registers the Prometheus `http_request_duration_seconds`
   histogram, declares the `-zipkin` (default `$ZIPKIN`) and `-port`
   (default `8084`) flags, and registers `mongodb.Mongo` under the name
   `"mongodb"` in the DB registry. Other packages declare more flags in their
   own `init()` (`-database`, `-mongo-*`, `-link-domain`); see
   [Configuration, Build and Deployment](../operations/build-and-deploy.md).
2. `flag.Parse()`, then a logfmt logger to stderr with UTC timestamp and caller.
3. The service discovers its own outbound IP by "dialing" UDP `8.8.8.8:80`
   (no packet is sent); failure exits the process. The IP is only used to label
   the Zipkin endpoint.
4. Tracer: a `NoopTracer` when no Zipkin address is set; otherwise a Zipkin
   HTTP collector and tracer. It is installed as the global OpenTracing tracer.
5. **Database connection loop**: `db.Init()` is called repeatedly until it
   succeeds. If no database was selected (`ErrNoDatabaseSelected`) the process
   exits with `log.Fatal`; any other error (for example MongoDB unreachable,
   which mgo reports after a 5 s dial timeout) is logged and retried with no
   additional back-off. The HTTP server is not started until the database is
   reachable.
6. Build the decorated service, endpoints and router, wrap the router in the
   common HTTP instrumentation middleware.
7. Start `http.ListenAndServe(":<port>")` in a goroutine and a SIGINT/SIGTERM
   listener in another; both send into one error channel. The first value
   received is logged as `exit` and `main` returns. There is no graceful
   connection draining.

Observability wiring is detailed in
[Logging, Metrics and Tracing](../operations/observability.md); the database
registry in [Persistence Layer and MongoDB Backend](persistence.md).

## Health semantics

`Health()` returns two entries: `user` (always `OK`) and `user-db`, whose status
is `OK` or `err` depending on `db.Ping()`. Each entry carries the current time
as a string.

## Extension seams

- New storage backends implement `db.Database` and call `db.Register(name, impl)`;
  they are selected at runtime via `-database` / `USER_DATABASE`.
- Cross-cutting service behaviour is added as another `api.Middleware`.
- New routes require a service method, an endpoint constructor, a field on
  `Endpoints`, and a route plus decoder in `MakeHTTPHandler`.
