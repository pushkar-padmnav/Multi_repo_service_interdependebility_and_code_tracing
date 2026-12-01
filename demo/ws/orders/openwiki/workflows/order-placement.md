---
type: workflow
title: Order placement workflow
description: End-to-end trace of POST /orders — request validation, parallel async fetches, total calculation with the 4.99 dispatch fee, billing authorisation, dispatch, MongoDB persistence, timeouts and how failures map to HTTP status codes.
tags: [workflow, orders, billing, dispatch, async, error-handling]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.144Z
sources:
  - id: openwiki-source-e66442fbd0c66df848544303
    resource: repo://src/main/java/works/acme/lamps/orders/controllers/OrdersController.java
generated: { by: "claude-code", at: "2026-11-30T12:14:35.144Z" }
---

# Order placement workflow

`POST /orders` is implemented by `OrdersController.newOrder`
(`src/main/java/works/acme/lamps/orders/controllers/OrdersController.java`). It is the only
write path in the service.

## Request

```json
{
  "customer": "http://user/customers/57a98d98e4b00679b4a830af",
  "address":  "http://user/addresses/57a98d98e4b00679b4a830ad",
  "card":     "http://user/cards/57a98d98e4b00679b4a830ae",
  "items":    "http://carts/carts/579f21ae98684924944651bf/items"
}
```

The body binds to `NewOrderResource` (four `URI`s). The client supplies links, not data — the
service dereferences them itself. See
[Downstream service integration](../integrations/downstream-services.md).

## Step by step

1. **Validate.** If any of `address`, `customer`, `card`, `items` is null, throw
   `InvalidOrderException` → **406 Not Acceptable**. The `@URL` annotations are not enforced
   because the parameter is not `@Valid`.
2. **Fan out.** Four `AsyncGetService` calls start immediately and in parallel:
   `getResource` for address, customer and card (HAL), and `getDataList` for items (plain JSON
   list).
3. **Total.** Wait for items, then `calculateTotal` = Σ(`quantity × unitPrice`) + **4.99**
   flat dispatch fee, as a `float`.
4. **Authorise payment.** Wait for address, card and customer, build
   `BillingRequest(address, card, customer, amount)` and `POST` it to the billing URI. If the
   response body is `null` → `BillingDeclinedException("Unable to parse authorisation packet")`;
   if `authorised` is false → `BillingDeclinedException(message)`. Both map to **406**.
5. **Ship.** Parse `customerId` from the customer resource's `self` href (the trailing
   `[\w-]+` segment; failure → `IllegalStateException`), then `POST new Shipment(customerId)`
   to the dispatch URI. The shipment's `name` is the customer id and its `id` a fresh UUID; the
   dispatch response becomes the stored shipment.
6. **Persist.** Build `CustomerOrder(null, customerId, customer, address, card, items, shipment,
   now, amount)` and `customerOrderRepository.save(order)`.
7. **Respond.** Return the saved order with **201 Created**.

```
client ─POST /orders─► OrdersController
          ├─ async GET address ┐
          ├─ async GET customer├─(wait)─► POST billing ─(authorised?)─► POST dispatch ─► Mongo save ─► 201
          ├─ async GET card    ┘
          └─ async GET items ──► total (+4.99)
```

## Timeouts

Every `Future.get` uses `http.timeout` seconds (default 5). The timeout applies to each wait
individually, not the whole request, so a slow chain (fetches → billing → dispatch) can take
several multiples of the timeout. A `TimeoutException` is wrapped in
`IllegalStateException("Unable to create order due to timeout from one of the services.")`.

## Failure mapping

| Failure | Exception | HTTP status |
| --- | --- | --- |
| Missing link in request | `InvalidOrderException` (`@ResponseStatus(NOT_ACCEPTABLE)`) | 406 |
| Billing returns null body or `authorised: false` | `BillingDeclinedException` (`@ResponseStatus(NOT_ACCEPTABLE)`) | 406 |
| Any wait exceeds `http.timeout` | `IllegalStateException` | 500 |
| Downstream HTTP error / IO / interruption | `ExecutionException` etc. → `IllegalStateException` | 500 |
| Customer href has no parsable id | `IllegalStateException` | 500 |

## Consistency caveats

The flow is not transactional and has no compensation:

- If dispatch or the Mongo save fails after billing authorised, the payment authorisation is not
  reversed.
- If the save fails after dispatch succeeded, a shipment exists with no stored order.
- Retrying a failed POST repeats billing and dispatch, since there is no idempotency key.

## Observability of the flow

The billing request and response are logged at `INFO`; other steps log at `DEBUG`. The billing
request log line includes full card details (see
[Order data model and persistence](../concepts/order-data-model.md)). Failed requests are not
recorded in the latency histogram because the interceptor observes in `postHandle`.

## Tests

Only the happy path is covered, by the Dredd contract test whose billing mock always
authorises — see [Testing strategy](../testing/test-strategy.md).
