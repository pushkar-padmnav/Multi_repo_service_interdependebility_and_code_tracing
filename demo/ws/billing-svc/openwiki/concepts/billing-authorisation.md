---
type: concept
title: Billing Authorisation Rules
description: The billing domain Service, how it authorises or declines an amount against a configurable threshold, how zero, negative and malformed amounts are rejected, what the health check reports, and the resulting HTTP/OpenAPI contract.
tags: [domain, billing, authorisation, api, health]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:36.163Z
sources:
  - id: openwiki-source-f086918c1f1d08ed6f26d817
    resource: repo://api-spec/billing.json
  - id: openwiki-source-582b7d514f988de607620090
    resource: repo://service_test.go
  - id: openwiki-source-7c1503621226f87f62b74fe2
    resource: repo://service.go
  - id: openwiki-source-7a406599a09e47d28454bb44
    resource: repo://transport.go
generated: { by: "claude-code", at: "2026-11-30T12:14:36.163Z" }
---

# Billing Authorisation Rules

The billing service answers one business question: *may this order total be billed?* It holds no state and talks to no payment provider or database; the decision is a pure comparison against a threshold fixed at startup.

## The `Service` interface

`service.go` defines the domain boundary:

```go
type Service interface {
    Authorise(total float32) (Authorisation, error)
    Health() []Health
}
```

- `Authorisation{Authorised bool, Message string}` serialises as `{"authorised": ..., "message": ...}`.
- `Health{Service, Status, Time string}` serialises as `{"service", "status", "time"}`.
<!-- openwiki: broken internal link [/openwiki/architecture/request-pipeline.md] link "/openwiki/architecture/request-pipeline.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
- `Middleware func(Service) Service` is the decoration seam used by logging (see [HTTP Request Pipeline](/openwiki/architecture/request-pipeline.md)).

The only implementation is the unexported `service` struct returned by `NewAuthorisationService(declineOverAmount float32)`. Its doc comment still refers to "lamps and tags" from a template and is not meaningful.

## Decision rules

`Authorise(amount)` evaluates in this order:

| Input | Result |
| --- | --- |
| `amount == 0` | error `ErrInvalidBillingAmount` ("Invalid billing amount") |
| `amount < 0` | error `ErrInvalidBillingAmount` |
| `0 < amount <= declineOverAmount` | `{authorised: true, message: "Billing authorised"}` |
| `amount > declineOverAmount` | `{authorised: false, message: "Billing declined: amount exceeds <threshold formatted %.2f>"}` |

<!-- openwiki: broken internal link [/openwiki/operations/runtime-and-deployment.md] link "/openwiki/operations/runtime-and-deployment.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
The threshold is inclusive: an amount exactly equal to it is authorised. A decline is a successful response (`authorised: false`), not an error. The threshold comes from the `-decline` flag, default `105` (see [Runtime Configuration and Deployment](/openwiki/operations/runtime-and-deployment.md)). Amounts are `float32`, so very precise totals are compared at single-precision.

## Invalid amounts across layers

Validation is split between transport and domain:

- **Missing or zero amount** is caught first by `decodeAuthoriseRequest`, which treats `amount == 0.0` as "key absent" and fails with `UnmarshalKeyError` (`Cannot unmarshal object key "amount" from JSON: <body>`). The service's own zero check is therefore only reached when `Authorise` is called directly (as in unit tests).
- **Negative amounts** pass the decoder and are rejected by the service with `ErrInvalidBillingAmount`.
- **Malformed JSON** fails in the decoder with the `encoding/json` error.

All three surface to HTTP clients as **500** responses with body `{"error": ..., "status_code": 500, "status_text": "Internal Server Error"}`; there is no 4xx distinction for client mistakes.

## Health

`Health()` returns a single-element slice: `{"service": "billing", "status": "OK", "time": time.Now().String()}`. It performs no dependency checks, so it reports OK whenever the process is serving. The HTTP response wraps it as `{"health": [...]}`.

## HTTP contract

<!-- openwiki: broken internal link [/openwiki/testing/test-strategy.md] link "/openwiki/testing/test-strategy.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
`api-spec/billing.json` is a Swagger 2.0 document used by Dredd contract tests (see [Testing Strategy](/openwiki/testing/test-strategy.md)):

- `GET /health` → 200 with an object requiring a `health` array of `{service, status, time}` strings.
- `POST /billingAuth` → 200 with an object requiring the boolean `authorised`. The spec does not declare a request body schema or the `message` field, nor any error responses; the Dredd hook supplies `{"amount": 10.00}` as the request body.

Example:

```
POST /billingAuth
{"amount": 120}
→ 200 {"authorised":false,"message":"Billing declined: amount exceeds 105.00"}
```

## Representative tests

`service_test.go` covers the authorised path (threshold 100, amount 10), the decline message format (threshold 10, amount 100), and errors for zero and negative amounts. `component_test.go` exercises the full HTTP path with threshold 99.99 and amount 9.99.

## Related pages

<!-- openwiki: broken internal link [/openwiki/architecture/request-pipeline.md] link "/openwiki/architecture/request-pipeline.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
- [HTTP Request Pipeline](/openwiki/architecture/request-pipeline.md)
<!-- openwiki: broken internal link [/openwiki/testing/test-strategy.md] link "/openwiki/testing/test-strategy.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
- [Testing Strategy](/openwiki/testing/test-strategy.md)
