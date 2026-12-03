# Payment payload samples

## serves: POST /paymentAuth (payment/payment)

**Accepts** (`AuthoriseRequest`, application/json). `amount` is required; 0 or missing is rejected, negative amounts are rejected by the service.

```json
{"amount": 40.5}
```

**Returns** (`Authorisation`, application/json). Errors return HTTP 500 with `{error, status_code, status_text}`.

```json
{"authorised": true, "message": "Payment authorised"}
```

Evidence: endpoints.go#L52, service.go#L17, transport.go#L58, transport.go#L98.

Skipped as ops: `GET /health`, `/metrics`. This service has no `calls` or `messaging` entries.
