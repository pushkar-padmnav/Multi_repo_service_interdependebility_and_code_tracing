# Payload samples

Source: OpenWiki files in `./openwiki` and `service-inventory/services.json`. Generated 2026-12-01.

| Status | Count |
|---|---|
| complete | 2 (1 accepts, 1 returns) |
| partial / type-only / none / unknown | 0 |

Ops endpoints `GET /health` and `/metrics` are left out, as the skill says. payment has no outbound calls and no messaging.

## payment (`payment/payment`)

### Serves `POST /paymentAuth`

**Accepts:** `AuthoriseRequest`, `application/json` (complete)

```json
{"amount": 40}
```

| Field | Type | Source | Required | Notes |
|---|---|---|---|---|
| `amount` | number (Go float32) | example | yes | Missing or 0 gives HTTP 500 `UnmarshalKeyError`. A negative amount gives HTTP 500 `Invalid payment amount`. Keys match case-insensitively, so `{"Amount":40}` also works. Other examples: `10.00` (Dredd hook), `9.99` (component test). |

No path or query parameters. The Swagger spec defines no request body.

**Returns:** `Authorisation`, HTTP 200, `application/json; charset=utf-8` (complete)

```json
{"authorised": true, "message": "Payment authorised"}
```

```json
{"authorised": false, "message": "Payment declined: amount exceeds 105.00"}
```

| Field | Type | Source | Notes |
|---|---|---|---|
| `authorised` | boolean | example | Required in Swagger. It is false when amount is above `-decline` (default 105). An amount equal to the limit is authorised. |
| `message` | string | example | Either the authorised text or the declined text, with the limit formatted as `%.2f`. |

A decline is still an HTTP 200. Every error is an HTTP 500 with this body:

```json
{"error": "<message>", "status_code": 500, "status_text": "Internal Server Error"}
```

Evidence: `openwiki/http-api.md#post-paymentauth`, `openwiki/architecture.md#service-layer-servicego`, `openwiki/quickstart.md`, `openwiki/build-test-ci.md`.

## Open questions

1. The Swagger spec calls the 200 response a `paymentAuth` object. The wiki does not say whether that is only a schema name or a wrapper key in the JSON. The wiki's examples show an unwrapped `{authorised, message}` body.
2. The wiki does not give Go json struct tags for `AuthoriseRequest` or `Authorisation`. The field names come from the wiki's JSON examples.
