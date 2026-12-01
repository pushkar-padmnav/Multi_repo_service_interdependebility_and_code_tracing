---
type: "Reference"
title: "HTTP API"
description: "Routes exposed by the payment service (POST /paymentAuth, GET /health, /metrics), their JSON request and response shapes, validation and error behaviour, and the Swagger spec and Dredd hooks used to contract-test them."
tags: [api, http, swagger, dredd, errors]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:26:30.975Z
sources:
  - id: openwiki-source-3b8966d4cef96738b47d7809
    resource: repo://api-spec/hooks.js
  - id: openwiki-source-67094bc512a7498f65a9bd90
    resource: repo://api-spec/payment.json
  - id: openwiki-source-7ee55b5944ae99b39712fb2f
    resource: repo://endpoints.go
  - id: openwiki-source-7c1503621226f87f62b74fe2
    resource: repo://service.go
  - id: openwiki-source-7a406599a09e47d28454bb44
    resource: repo://transport.go
generated: { by: "claude-code", at: "2026-12-01T12:26:30.975Z" }
---

# HTTP API

All routes are mounted in `MakeHTTPHandler` (`transport.go`). The binary listens on `-port` (default `8080`); the README and `docker-compose.yml` publish the container on host port `8082`.

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/paymentAuth` | Authorise a payment amount |
| `GET` | `/health` | Liveness/health report |
| any | `/metrics` | Prometheus metrics (`promhttp.Handler()`) |

## `POST /paymentAuth`

**Request body**

```json
{"amount": 40}
```

Decoded into `AuthoriseRequest{Amount float32}`. Go's `encoding/json` matches keys case-insensitively, so the README's `{"Amount":40}` also works.

**Successful response** (HTTP 200, `application/json; charset=utf-8`): the `Authorisation` struct.

```json
{"authorised": true, "message": "Payment authorised"}
```

```json
{"authorised": false, "message": "Payment declined: amount exceeds 105.00"}
```

A declined payment is *not* an HTTP error — it is a 200 with `authorised: false`. The limit is the `-decline` flag (default `105`); amounts equal to the limit are authorised. See [Architecture](architecture.md#service-layer-servicego) for the decision logic.

**Errors** — every error is rendered by `encodeError` as HTTP **500** with body:

```json
{"error": "<message>", "status_code": 500, "status_text": "Internal Server Error"}
```

| Situation | Where detected | `error` text |
|---|---|---|
| Body is not valid JSON | `decodeAuthoriseRequest` | Go JSON unmarshal error |
| `amount` missing or `0` | `decodeAuthoriseRequest` | `Cannot unmarshal object key "amount" from JSON: <body>` (`UnmarshalKeyError`) |
| Negative amount | `service.Authorise` | `Invalid payment amount` (`ErrInvalidPaymentAmount`) |
| Circuit breaker open | go-kit `HandyBreaker` | breaker error |

Notes:

- A zero amount is rejected at the transport layer before reaching the service, so the service's own zero check only matters for in-process callers.
- Service errors travel inside `AuthoriseResponse.Err`; `encodeAuthoriseResponse` checks it and calls `encodeError`.
- `encodeError` calls `WriteHeader` before setting `Content-Type`, so the JSON content-type header is not actually applied to error responses.
- Client-side validation errors still produce 500, not 4xx.

## `GET /health`

Always returns 200:

```json
{"health": [{"service": "payment", "status": "OK", "time": "2016-12-14 12:22:04.716316395 +0000 UTC"}]}
```

`time` is `time.Now().String()` at request time. The handler does not check any dependency.

## `/metrics`

Standard Prometheus exposition, including the `http_request_duration_seconds` histogram (labels `method`, `path`, `status_code`, `isWS`) recorded by the instrumentation middleware in `wiring.go`.

## Cross-cutting behaviour

- Both go-kit routes are wrapped in a handy circuit breaker (`breaker.NewBreaker(0.2)`).
- Incoming OpenTracing/Zipkin headers are extracted (`opentracing.FromHTTPRequest`) and server spans are named `POST /paymentAuth` and `GET /health`.
- Transport errors are logged through the go-kit logger.

## Contract spec and Dredd hooks

`api-spec/payment.json` is a Swagger 2.0 document (host `payment`, base path `/`, JSON in/out) describing:

- `GET /health` → 200 with `health` (required array of `{service, status, time}` strings).
- `POST /paymentAuth` → 200 with `paymentAuth` object (required boolean `authorised`).

The spec defines no request body for `/paymentAuth`; `api-spec/hooks.js` fills the gap with a Dredd `before` hook on `"/paymentAuth > POST"` that sets `Content-Type: application/json` and body `{"amount": 10.00}`. With the default limit of 105 that request is authorised. The spec is exercised by the container test — see [Build, Test and CI](build-test-ci.md#container-api-test-testcontainerpy).
