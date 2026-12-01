---
type: workflow
title: Order Creation Flow
description: Step-by-step behaviour of POST /orders — request validation, parallel fetches from user and cart services, total calculation, payment authorisation, shipment creation, MongoDB persistence, timeouts and HTTP error mapping.
tags: [orders, workflow, payment, shipping, async, error-handling]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:29:11.012Z
sources:
  - id: openwiki-source-ef5f7f18041c50daa5a367bc
    resource: repo://src/main/java/works/weave/socks/orders/controllers/OrdersController.java
  - id: openwiki-source-94883d7cca7c1a55fba0eb11
    resource: repo://src/main/java/works/weave/socks/orders/entities/Shipment.java
  - id: openwiki-source-360afe9f50f425083e365e67
    resource: repo://src/main/java/works/weave/socks/orders/resources/NewOrderResource.java
generated: { by: "claude-code", at: "2026-12-01T12:29:11.012Z" }
---

# Order Creation Flow

`POST /orders` (JSON) is handled by `OrdersController.newOrder`. It is the only write path with custom logic; everything else is plain Spring Data REST (see [Persistence and REST API](../architecture/persistence-and-rest-api.md)).

## Request

```json
{
  "customer": "http://user/customers/57a98d98e4b00679b4a830af",
  "address":  "http://user/addresses/57a98d98e4b00679b4a830ad",
  "card":     "http://user/cards/57a98d98e4b00679b4a830ae",
  "items":    "http://cart/carts/579f21ae98684924944651bf/items"
}
```

`NewOrderResource` holds four `URI`s. They carry Hibernate `@URL` annotations, but the controller parameter is not annotated `@Valid`, so those constraints are **not enforced**; the only validation is a null check.

## Steps

1. **Presence check.** If any of `address`, `customer`, `card`, `items` is missing, throw `InvalidOrderException` → **406 Not Acceptable**.
2. **Parallel fetches.** Four `@Async` calls start at once via `AsyncGetService`:
   - customer, address, card: `GET` with `Accept: application/hal+json`, deserialised as HAL `Resource<T>`;
   - items: `GET` with `Accept: application/json`, deserialised as `List<Item>`.
3. **Total.** Wait for items, then `total = Σ(quantity × unitPrice) + 4.99` (a flat shipping fee always added), computed as a `float`.
4. **Payment.** Wait for address, card and customer; `POST` a `PaymentRequest{address, card, customer, amount}` to `http://payment[.domain]/paymentAuth`. A `null` response or `authorised == false` throws `PaymentDeclinedException` (message from the response, or "Unable to parse authorisation packet") → **406**.
5. **Customer ID.** Parse the ID from the customer resource's self link using the regex `[\w-]+$` (last path segment). No match → `IllegalStateException` → 500.
6. **Shipping.** `POST` a new `Shipment` to `http://shipping[.domain]/shipping`. The shipment's `name` is the customer ID and its `id` is a freshly generated random UUID.
7. **Persist.** Build a `CustomerOrder` (null ID, customer ID, full customer/address/card/items snapshots, shipment response, current date, total) and save it with `CustomerOrderRepository.save`. The saved document is returned with **201 Created**.

## Timeouts

Every `Future.get` uses `http.timeout` (default 5) **seconds**. The timeout applies per wait, not to the request as a whole, so the worst-case latency is several multiples of the setting. Calls already started are not cancelled on timeout.

## Error mapping

| Condition | Exception | HTTP status |
|---|---|---|
| Missing field | `InvalidOrderException` (`@ResponseStatus(NOT_ACCEPTABLE)`) | 406 |
| Payment declined / unparseable | `PaymentDeclinedException` (`@ResponseStatus(NOT_ACCEPTABLE)`) | 406 |
| Any downstream wait times out | `TimeoutException` → `IllegalStateException("...timeout from one of the services.")` | 500 |
| Downstream non-2xx, connection error, interrupt | `ExecutionException`/`IOException`/`InterruptedException` → `IllegalStateException("...unspecified IO error.")` | 500 |

Both 406 exceptions extend `IllegalStateException` but are thrown directly inside the `try`, and the `catch` clauses only handle timeout/IO/execution/interrupt exceptions, so they propagate with their own status.

## Consistency caveats

There is no transaction or compensation across services. If payment is authorised but shipping or the Mongo save then fails, the payment is not reversed; if shipping succeeds but the save fails, the shipment exists with no order. The `values.PaymentRequest`/`PaymentResponse` types are used here; the identically named classes in `resources/` are unused by this flow.

## Testing

The flow is exercised end-to-end only by the Dredd container test, whose mocks always authorise payment — see [Test Strategy](../testing/test-strategy.md). See also [Architecture Overview](../architecture/overview.md).
