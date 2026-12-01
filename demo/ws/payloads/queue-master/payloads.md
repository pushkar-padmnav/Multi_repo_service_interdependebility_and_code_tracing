# Payload samples

Generated 2026-12-01 from the OpenWiki files in `./openwiki` (no MCP server). Machine-readable version: `payloads.json`.

| Status | Count |
|---|---|
| complete | 1 |
| partial / type-only / none / unknown | 0 |

## queue-master (`queue-master/queue-master`, worker)

Endpoints served: none (the only endpoints are the ops endpoints `GET /health` and `GET /prometheus`, which are skipped).
Outbound calls: none.

### Consumes `shipping-task` (RabbitMQ)

- **Type:** `works.weave.socks.shipping.entities.Shipment`, read with Jackson2JsonMessageConverter (default type Shipment when no type header is present)
- **Topology:** non-durable queue `shipping-task`, bound to topic exchange `shipping-task-exchange` with routing key `shipping-task`
- **Status:** complete

```json
{
  "id": "3f6c2b1e-8a4d-4c2e-9b7a-1d2e3f4a5b6c",
  "name": "shipment-42"
}
```

| Field | Type | Source | Note |
|---|---|---|---|
| `id` | string | model | Default is a random UUID; equals/hashCode use it; the handler does not read it |
| `name` | string | model | Default is empty; the only field the handler reads (it logs the name) |

Notes: no field is marked required. Missing fields keep their constructor defaults. The package name mirrors shipping's own `Shipment` so the publisher's type id resolves. The wiki has no JSON example, so the values above are dummies.

Evidence: `openwiki/messaging/shipping-task-consumer.md` (#message-conversion, #listener-pipeline, #handler-behaviour, #tests).

## Open questions

1. Is `Shipment.id` declared as `String` or `java.util.UUID`? If it is `UUID`, an id that is not a UUID would fail to deserialize.
2. What `__TypeId__` header value does the publisher send? The wiki does not show it.
3. Does the consumer accept unknown JSON properties (Jackson `FAIL_ON_UNKNOWN_PROPERTIES`)? This matters if the publisher's `Shipment` has more fields than `id` and `name`.
