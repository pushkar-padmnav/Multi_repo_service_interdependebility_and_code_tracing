---
type: architecture
title: MongoDB Persistence and Entities
description: How baskets and items are stored in MongoDB — the Basket and Item documents, the DBRef link between them, equality semantics, Spring Data repositories, DAO adapters and in-memory fakes, validation, and Mongo client settings.
tags: [persistence, mongodb, spring-data, entities, dao, validation]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.584Z
sources:
  - id: openwiki-source-2355f81d7cf522f8dbdaabd4
    resource: repo://pom.xml
  - id: openwiki-source-18c7f35c41140b3a078eba3c
    resource: repo://src/main/java/works/acme/lamps/basket/basket/BasketDAO.java
  - id: openwiki-source-d894d6b53782a1495ef8906a
    resource: repo://src/main/java/works/acme/lamps/basket/configuration/BeanConfiguration.java
  - id: openwiki-source-473ffa52e5eb1e59c85f7731
    resource: repo://src/main/java/works/acme/lamps/basket/entities/Basket.java
  - id: openwiki-source-52f8f7decf0de4f427078c7d
    resource: repo://src/main/java/works/acme/lamps/basket/entities/Item.java
  - id: openwiki-source-dde47e270297bdcc7444ea61
    resource: repo://src/main/java/works/acme/lamps/basket/item/FoundItem.java
  - id: openwiki-source-b127f31b9c6acbbb55ef17d0
    resource: repo://src/main/java/works/acme/lamps/basket/item/ItemDAO.java
  - id: openwiki-source-97f4b0134fd06f8777f052c0
    resource: repo://src/main/java/works/acme/lamps/basket/repositories/BasketRepository.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
  - id: openwiki-source-3f47080709fd87af135c3b1f
    resource: repo://src/test/java/works/acme/lamps/basket/repositories/ITItemRepository.java
generated: { by: "claude-code", at: "2026-11-30T12:14:35.584Z" }
---

# MongoDB Persistence and Entities

All state lives in a single MongoDB database (`data`) reached through
`spring.data.mongodb.uri=mongodb://${db:baskets-db}:27017/data`. Two document
types are persisted, each in its default Spring Data collection (`basket`,
`item`).

## Documents

### `Basket` (`entities/Basket.java`)

| Field | Mapping | Notes |
|---|---|---|
| `customerId` | public field, `@NotNull` | Business key used for every lookup |
| `id` | `@Id` | Mongo ObjectId, assigned on first save |
| `items` | `@DBRef List<Item>` | References to `item` documents, not embedded copies |

`add(Item)` and `remove(Item)` mutate the in-memory list and return `this`, so
callers persist with `basketDAO.save(basket.add(item))`. `remove` relies on
`Item.equals` (by `itemId`). `Basket.equals`/`hashCode` use `customerId` and
`id`, which is why tests can compare a saved basket with the original.

Because `items` is a `@DBRef`, the item document must already have an id when
the basket is saved — `ItemsController.addToBasket` saves the item first via
`ItemResource.create()` before appending it. Deleting a basket leaves its item
documents in place; only `DELETE /baskets/{id}/items/{itemId}` deletes an item
document.

### `Item` (`entities/Item.java`)

| Field | Notes |
|---|---|
| `id` (`@Id`) | Mongo id of this basket line |
| `itemId` (`@NotNull`) | Catalogue item identifier; the identity used inside a basket |
| `quantity` | Defaults to 1 in convenience constructors |
| `unitPrice` | `float`, defaults to 0 |

`Item.equals` compares **only `itemId`** (and `hashCode` is not overridden).
This is what lets `FoundItem` match a request body or a bare `new Item(itemId)`
against stored lines, and lets `Basket.remove` drop a line by catalogue id.
The copy constructors `Item(Item, int quantity)` and `Item(Item, String id)`
are used to produce updated lines without mutating the original. JavaBean
getters/setters exist solely for Jackson.

`HealthCheck` is a response DTO, not a persisted document.

## Repositories

- `BasketRepository extends MongoRepository<Basket, String>` adds a derived
  query `findByCustomerId`. Nothing enforces uniqueness of `customerId`; domain
  code takes the first result (`FirstResultOrDefault`). It is marked
  `@RepositoryRestResource(exported = false)`.
- `ItemRepository extends MongoRepository<Item, String>` with no extra queries,
  and is exported over Spring Data REST (see [REST API Endpoints](../api/rest-endpoints.md)).

## DAO layer and fakes

Domain classes depend on two narrow interfaces instead of Spring Data:

| Interface | Operations | Production adapter | Fake |
|---|---|---|---|
| `BasketDAO` | `delete`, `save`, `findByCustomerId` | `BeanConfiguration.getBasketDao` | `BasketDAO.Fake` — `HashMap` keyed by `customerId` |
| `ItemDAO` | `save`, `destroy`, `findOne` | `BeanConfiguration.getItemDao` (`findById(...).orElse(null)`) | `ItemDAO.Fake` — `HashMap` keyed by `itemId` |

The fakes are nested in the interfaces in `src/main` so unit tests can wire
controllers without Mongo. They differ from Mongo in a few ways worth knowing
when a unit test passes but production misbehaves:

- `Fake.save` returns `Map.put`'s previous value (often `null`), not the saved
  entity; production `save` returns the persisted entity.
- The fakes never assign ids. `ItemDAO.Fake.findOne` matches on `Item.id()`,
  which only works when the test supplied an id up front.
- The basket fake stores object references, so in-place mutations are visible
  without a save; Mongo requires an explicit save.

## Validation and client options

- `ValidationConfiguration` registers a `LocalValidatorFactoryBean` and a
  `ValidatingMongoEventListener`, so saving a `Basket` with a null `customerId`
  or an `Item` with a null `itemId` fails with a constraint violation before
  reaching Mongo.
- `MongoConfiguration` provides `MongoClientOptions` with
  `serverSelectionTimeout(10000)`, so requests fail after ~10 s when the
  database is unreachable instead of the driver's longer default.

## Integration tests

`ITBasketRepository` and `ITItemRepository` exercise the real repositories
with `@EnableAutoConfiguration`; the `de.flapdoodle.embed.mongo` test
dependency supplies an embedded MongoDB. They run under Failsafe, not
Surefire — see [Testing Strategy](../testing/test-strategy.md).

## Related pages

- [Resource and Contents Abstractions](resource-abstraction.md)
- [Configuration and Observability](../operations/configuration-and-observability.md)
