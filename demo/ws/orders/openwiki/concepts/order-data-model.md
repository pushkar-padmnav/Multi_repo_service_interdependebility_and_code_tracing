---
type: concept
title: Order data model and persistence
description: The CustomerOrder MongoDB document, its embedded customer/address/card/item/shipment snapshots, how the repository is exported over Spring Data REST, and the billing value objects.
tags: [data-model, mongodb, persistence, spring-data-rest, entities]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.144Z
sources:
  - id: openwiki-source-e66442fbd0c66df848544303
    resource: repo://src/main/java/works/acme/lamps/orders/controllers/OrdersController.java
  - id: openwiki-source-b8468817a7c7e09d5b830f59
    resource: repo://src/main/java/works/acme/lamps/orders/entities/Card.java
  - id: openwiki-source-9955aa5cb11c236288d9a0eb
    resource: repo://src/main/java/works/acme/lamps/orders/entities/CustomerOrder.java
  - id: openwiki-source-5fa108acbfab7181fda596e0
    resource: repo://src/main/java/works/acme/lamps/orders/entities/Item.java
  - id: openwiki-source-d6ba11d88b910f4b33e2b1a2
    resource: repo://src/main/java/works/acme/lamps/orders/entities/Shipment.java
  - id: openwiki-source-1702eb8768f13869cca81c52
    resource: repo://src/main/java/works/acme/lamps/orders/resources/BillingRequest.java
  - id: openwiki-source-6132fd5bc89b9db33ce03c79
    resource: repo://src/main/java/works/acme/lamps/orders/values/BillingRequest.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
  - id: openwiki-source-279e34ffdcd7b9618d12e804
    resource: repo://src/test/java/works/acme/lamps/orders/entities/UnitPojo.java
generated: { by: "claude-code", at: "2026-11-30T12:14:35.144Z" }
---

# Order data model and persistence

## CustomerOrder — the only aggregate the service owns

`CustomerOrder` (`entities/CustomerOrder.java`) is a `@Document` stored in MongoDB with fields:

| Field | Source at creation |
| --- | --- |
| `id` | Mongo-generated (`null` passed in, assigned on save) |
| `customerId` | Last path segment of the customer resource's HAL `self` href |
| `customer`, `address`, `card` | Full objects fetched from the user service |
| `items` | List fetched from the cart (basket items) URI |
| `shipment` | Response from the dispatch service |
| `date` | Creation time |
| `total` | Sum of `quantity × unitPrice` plus a 4.99 dispatch fee |

The order is a **denormalised snapshot**: customer, address, card and items are copied by value
at order time and are not kept in sync with the owning services afterwards. The class is
`@JsonIgnoreProperties(ignoreUnknown = true)`.

The flow that builds it is described in [Order placement workflow](../workflows/order-placement.md).

## Embedded / supporting entities

These classes mirror the JSON shapes returned by other services rather than collections this
service writes on its own:

- `Customer` — `firstName`, `lastName`, `username`, plus `addresses` and `cards` annotated
  `@DBRef(lazy = true)`.
- `Address` — `number`, `street`, `city`, `postcode`, `country`.
- `Card` — `longNum`, `expires`, `ccv`.
- `Item` — `itemId` (`@NotNull`), `quantity` (default 1), `unitPrice`. Equality is by `itemId`
  only.
- `Shipment` — `id`, `name`. The no-arg and name-only constructors generate a random UUID id.
  The controller creates `new Shipment(customerId)` as the dispatch request body.
- `Basket` — `customerId` and `@DBRef` items; present for shape compatibility, not used by the
  order flow.
- `HealthCheck` — `service`, `status`, `date`; used only by `/health`.

> **Sensitive data.** `Card` stores the full card number and CCV, and these are persisted inside
> every `CustomerOrder`. `Card.toString()` prints `longNum` and `ccv`, and both
> `BillingRequest.toString()` and `CustomerOrder.toString()` include the card, so the
> `LOG.info("Sending billing request: …")` line in `OrdersController` writes card details to
> logs.

## Repository and HTTP exposure

`CustomerOrderRepository extends MongoRepository<CustomerOrder, String>` and is annotated
`@RepositoryRestResource(path = "orders", itemResourceRel = "order")`. Spring Data REST
therefore exports:

- `GET /orders` — paged HAL collection,
- `GET /orders/{id}` — a single order,
- `GET /orders/search/customerId?custId=<id>` — `findByCustomerId`, used by front ends to list a
  customer's orders.

`POST /orders` is overridden by `OrdersController` (see
[Service architecture overview](../architecture/service-overview.md)).

The Mongo connection URI is `mongodb://${db:orders-db}:27017/data`, and `MongoConfiguration`
sets a 10 s server-selection timeout so an unreachable database fails requests rather than
hanging indefinitely.

## Request and billing value objects

- `resources/NewOrderResource` — the POST body: four `URI` fields `customer`, `address`,
  `card`, `items`, each annotated `@URL`. No `@Valid` is applied on the controller parameter,
  so the explicit null check in the controller is the effective validation.
- `values/BillingRequest` (`address`, `card`, `customer`, `amount`) and
  `values/BillingResponse` (`authorised`, `message`) — the payloads exchanged with the billing
  service. Identical copies exist in the `resources` package; only the `values` versions are
  imported by `OrdersController`, so the `resources` copies are dead code.

## Test coverage

`UnitPojo` uses OpenPojo to assert that the `entities` package contains exactly **8** classes
and that each has working getters/setters and no public non-final fields. Adding or removing an
entity class requires updating `EXPECTED_CLASS_COUNT`. See
[Testing strategy](../testing/test-strategy.md).
