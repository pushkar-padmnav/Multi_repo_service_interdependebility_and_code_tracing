# Sample payloads

Generated 2026-12-01 from the OpenWiki files in `./openwiki` (no MCP server, no source code). Machine-readable version: `payloads.json`. Tracing notes: `_notes/shipping.md`.

Ops endpoints `GET /health` and `GET /metrics` are skipped.

## shipping (`shipping/shipping`)

### Serves: `POST /shipping`

**Accepts:** `Shipment`, JSON. Status: complete.

```json
{
  "id": "3f6c2a9e-8b1d-4c57-9e0a-2d4b7f1c8a65",
  "name": "order-1"
}
```

| Field | Type | Source | Note |
|---|---|---|---|
| `id` | string | model | Optional. The server assigns a random UUID if it is missing. |
| `name` | string | example | From the quickstart curl: `{"name":"order-1"}` |

**Returns:** HTTP 201, the same `Shipment` echoed back. Status: complete.

```json
{
  "id": "3f6c2a9e-8b1d-4c57-9e0a-2d4b7f1c8a65",
  "name": "order-1"
}
```

- `id` comes from the request, or is the generated UUID when the request had none (traced).
- The endpoint returns 201 even if the RabbitMQ publish fails.

Evidence: `openwiki/architecture/shipping-http-api.md#post-shipping-flow`, `#shipment`; `openwiki/quickstart.md`.

### Serves: `GET /shipping`

**Accepts:** no body and no parameters. **Returns:** a fixed string (stub). Status: complete.

```json
"GET ALL Shipping Resource."
```

Evidence: `openwiki/architecture/shipping-http-api.md#endpoints`.

### Serves: `GET /shipping/{id}`

**Accepts:** path parameter `id` (type not stated). **Returns:** a string (stub; nothing is looked up). Status: complete.

```json
"GET Shipping Resource with id: 3f6c2a9e-8b1d-4c57-9e0a-2d4b7f1c8a65"
```

Evidence: `openwiki/architecture/shipping-http-api.md#endpoints`.

### Publishes: RabbitMQ `shipping-task`

`convertAndSend("shipping-task", shipment)` on the default exchange, with routing key `shipping-task`. Serialized by Jackson2JsonMessageConverter, with Spring AMQP type-id headers. Status: complete.

```json
{
  "id": "3f6c2a9e-8b1d-4c57-9e0a-2d4b7f1c8a65",
  "name": "order-1"
}
```

| Field | Type | Source | Note |
|---|---|---|---|
| `id` | string | example | Always set: from the client or a generated UUID |
| `name` | string | example | From the POST body |

- One message is published for each accepted `POST /shipping`. If publishing fails, the message is lost.
- The queue is non-durable. The topic exchange `shipping-task-exchange` is declared but is not used for publishing.

Evidence: `openwiki/integrations/rabbitmq-shipping-queue.md#message-format-and-publishing`.

## Open questions

1. `POST /shipping`: does the service reject any body, for example one with no `name` or with unknown fields? The wiki states no validation. Only `HealthCheck` is documented as ignoring unknown properties.
2. `shipping-task` message: what are the Spring AMQP type-id header key and value? The wiki does not give them, and a consumer may depend on them.
3. The `GET` stubs: is the response content type plain text or a JSON string? The wiki does not say.
4. `GET /shipping/{id}`: what type is the `id` path variable? The wiki does not say.
