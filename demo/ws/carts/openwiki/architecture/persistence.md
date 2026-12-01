---
type: architecture
title: MongoDB Persistence
description: How the carts service stores carts and items in MongoDB — document shapes, DBRef links from carts to item documents, Spring Data repositories behind DAO adapters, validation on save, client options and connection configuration.
tags: [mongodb, persistence, spring-data, dbref, validation]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:31:12.377Z
sources:
  - id: openwiki-source-3b8966d4cef96738b47d7809
    resource: repo://api-spec/hooks.js
  - id: openwiki-source-c8bf07cc9b8155ee63ceb9bb
    resource: repo://src/main/java/works/weave/socks/cart/cart/CartResource.java
  - id: openwiki-source-6cedc76df822c9e7805035f2
    resource: repo://src/main/java/works/weave/socks/cart/configuration/BeanConfiguration.java
  - id: openwiki-source-6d322812acd22d66eeb1a2a1
    resource: repo://src/main/java/works/weave/socks/cart/configuration/MongoConfiguration.java
  - id: openwiki-source-c2391ac08e4400bf6e7d5b6e
    resource: repo://src/main/java/works/weave/socks/cart/configuration/ValidationConfiguration.java
  - id: openwiki-source-7c5a19d2f77da6db94afed55
    resource: repo://src/main/java/works/weave/socks/cart/controllers/ItemsController.java
  - id: openwiki-source-8e71088d796f304b27c3c692
    resource: repo://src/main/java/works/weave/socks/cart/entities/Cart.java
  - id: openwiki-source-3b303c6775b53ca009479ed3
    resource: repo://src/main/java/works/weave/socks/cart/entities/Item.java
  - id: openwiki-source-7a780cc4c4d3afc651720a15
    resource: repo://src/main/java/works/weave/socks/cart/item/ItemResource.java
  - id: openwiki-source-77de11f530bdc1fe1dad9235
    resource: repo://src/main/java/works/weave/socks/cart/repositories/CartRepository.java
  - id: openwiki-source-ece093ad10b91f3da0b7e34f
    resource: repo://src/main/resources/application.properties
generated: { by: "claude-code", at: "2026-12-01T12:31:12.377Z" }
---

# MongoDB Persistence

All durable state lives in MongoDB. The service uses Spring Data MongoDB repositories,
wrapped behind its own `CartDAO`/`ItemDAO` interfaces (see
[Service Architecture Overview](overview.md)).

## Connection

`src/main/resources/application.properties` sets

```
spring.data.mongodb.uri=mongodb://${db:carts-db}:27017/data
```

so the service connects to host `carts-db` (override with the `db` property / env var)
on port 27017, database `data`. `MongoConfiguration` supplies a `MongoClientOptions` bean
with a **10 000 ms server-selection timeout** and is ordered `@AutoConfigureBefore(
MongoAutoConfiguration.class)` so Boot's auto-configured client picks it up. If Mongo is
unreachable, repository calls fail after that timeout and `/health` reports `carts-db`
as `err` (see [Configuration and Observability](../operations/observability-and-configuration.md)).

## Documents

Two `@Document` entity classes map to collections named after the class: `cart` and
`item`.

**`Cart`** (`entities/Cart.java`)

| Field | Mapping | Notes |
|---|---|---|
| `id` | `@Id` | Mongo ObjectId, assigned on first save |
| `customerId` | `@NotNull`, public field | The lookup key; not declared unique |
| `items` | `@DBRef List<Item>` | References into the `item` collection, not embedded copies |

**`Item`** (`entities/Item.java`)

| Field | Mapping | Notes |
|---|---|---|
| `id` | `@Id` | Mongo ObjectId of the cart line |
| `itemId` | `@NotNull(message = "Item Id must not be null")` | Catalogue product id |
| `quantity` | int | Defaults to 1 |
| `unitPrice` | float | Defaults to 0 |

The Dredd fixture in `api-spec/hooks.js` shows the stored shape: a cart document with
`"items":[{"$ref":"item","$id":ObjectID(...)}]` and a separate item document with
`itemId`, `quantity` and `unitPrice`.

### Consequences of DBRef

- A cart line is two documents. Adding a new item saves the `Item` first (so it has an
  `id`) and then saves the cart with the reference appended.
- Changing a quantity (`PATCH`, or `POST` of an existing `itemId`) only re-saves the item
  document with the same `id`; the cart document is untouched and sees the new quantity
  on the next load.
- Removing a line updates the cart and then deletes the item document. Deleting a whole
  cart (`DELETE /carts/{id}` or after a merge) removes only the cart document; its item
  documents are left orphaned in the `item` collection.
- Merge copies references: the merged cart points at the same item documents the session
  cart used.

## Repositories and DAO adapters

| Repository | Extra query | REST export |
|---|---|---|
| `CartRepository extends MongoRepository<Cart, String>` | `findByCustomerId(String)` returning `List<Cart>` | `@RepositoryRestResource(exported = false)` |
| `ItemRepository extends MongoRepository<Item, String>` | — | exported by Spring Data REST |

`BeanConfiguration` builds the production DAOs:

- `CartDAO.save/delete/findByCustomerId` delegate directly to `CartRepository`.
- `ItemDAO.save/destroy` delegate to `ItemRepository`; `findOne(id)` maps
  `findById(id).orElse(null)`, so a missing item yields `null` rather than an exception.

Because `customerId` is not unique, multiple carts could exist for one customer; the
resource layer always uses the **first** result of `findByCustomerId`
([Cart and Item Resource Model](../domain/cart-and-item-resources.md)).

## Validation

`ValidationConfiguration` registers a `LocalValidatorFactoryBean` and a
`ValidatingMongoEventListener`. Bean-validation constraints are therefore checked before
every save: a cart with a null `customerId` or an item with a null `itemId` is rejected
with a `ConstraintViolationException` instead of being written.

## Testing

`ITCartRepository` and `ITItemRepository` exercise the real repositories against an
embedded MongoDB (`de.flapdoodle.embed.mongo`) under the Maven failsafe plugin; unit tests
substitute the DAO fakes. See [Testing Strategy](../testing/testing-strategy.md).
