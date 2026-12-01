---
type: design-pattern
title: Resource and Contents Abstractions
description: The lazy Supplier/Runnable domain layer between controllers and DAOs — Resource, Contents, HasContents, BasketResource, BasketContentsResource, ItemResource, FoundItem and FirstResultOrDefault — including implicit basket creation, itemId-based lookup, and evaluation pitfalls.
tags: [domain, design-pattern, lazy-evaluation, basket, item]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.584Z
sources:
  - id: openwiki-source-e95c652bba1db5a9be4372ce
    resource: repo://src/main/java/works/acme/lamps/basket/action/FirstResultOrDefault.java
  - id: openwiki-source-8704f6e62d880827123b6193
    resource: repo://src/main/java/works/acme/lamps/basket/basket/BasketContentsResource.java
  - id: openwiki-source-cbed65727c47a0ee2714e621
    resource: repo://src/main/java/works/acme/lamps/basket/basket/BasketResource.java
  - id: openwiki-source-ff02df0c046b5b8536989927
    resource: repo://src/main/java/works/acme/lamps/basket/controllers/ItemsController.java
  - id: openwiki-source-dde47e270297bdcc7444ea61
    resource: repo://src/main/java/works/acme/lamps/basket/item/FoundItem.java
  - id: openwiki-source-b32b44f735a2cbe506cc7899
    resource: repo://src/main/java/works/acme/lamps/basket/item/ItemResource.java
  - id: openwiki-source-309c60653e9eb156b53e4cbe
    resource: repo://src/test/java/works/acme/lamps/basket/basket/UnitBasketResource.java
  - id: openwiki-source-a487e5405c444f79cf971527
    resource: repo://src/test/java/works/acme/lamps/basket/item/UnitItemResource.java
generated: { by: "claude-code", at: "2026-11-30T12:14:35.584Z" }
---

# Resource and Contents Abstractions

Between the controllers and the DAO interfaces sits a small, functional-style
domain layer in `basket/`, `item/` and `action/`. Every operation returns a
`java.util.function.Supplier` (reads/creates) or `Runnable` (writes); the
controller decides when to trigger it with `.get()` or `.run()`. Objects are
cheap, stateless wrappers around a DAO plus an identifier and are created per
request.

## Interfaces

| Interface | Methods | Meaning |
|---|---|---|
| `Resource<T>` | `destroy(): Runnable`, `create(): Supplier<T>`, `value(): Supplier<T>`, `merge(T): Runnable` | A persisted thing that can be loaded, created, deleted and merged with another instance |
| `Contents<T>` | `contents(): Supplier<List<T>>`, `add(Supplier<Item>)`, `delete(Supplier<Item>)` | A mutable collection owned by a resource |
| `HasContents<T extends Contents>` | `contents(): Supplier<T>` | A resource that exposes a `Contents` view |

`Resource.BasketFake` is an in-memory `Resource<Basket>` used by
`UnitBasketContentsResource`; its `merge` returns `null`.

## `BasketResource` — a basket by `customerId`

- **`value()`** returns a `FirstResultOrDefault` over
  `basketDAO.findByCustomerId(customerId)`. If the list is empty, the default
  supplier calls `create().get()` (saving `new Basket(customerId)`) and then
  recursively calls `value().get()` to re-read the stored basket. This is the
  mechanism behind "GET never 404s": any read implicitly creates a basket.
  Note that the DAO query runs when `value()` is *called*, not when the
  returned supplier is evaluated, and that the recursion relies on the save
  being immediately visible to `findByCustomerId`.
- **`create()`** saves a new empty basket.
- **`destroy()`** deletes `value().get()` — so destroying a non-existent basket
  first creates it and then deletes it, leaving the store empty
  (`UnitBasketResource.whenDestroyOnEmptyStillEmpty`).
- **`merge(other)`** iterates `other.contents()` and runs
  `contents().get().add(() -> item)` for each one. No de-duplication by
  `itemId` and no quantity summing.
- **`contents()`** returns a `BasketContentsResource` whose parent supplier
  is this `BasketResource`.

## `BasketContentsResource` — the item list of a basket

Holds the `BasketDAO` and a `Supplier<Resource<Basket>>` parent.
`contents()` re-reads the parent basket each time. `add` and `delete` reload
the parent basket, mutate it with `Basket.add`/`Basket.remove`, and save it
through the DAO. Removal uses `Item.equals`, so passing `new Item(itemId)` is
enough to delete a line (`UnitBasketContentsResource.shouldDeleteItemFromBasket`).

## `ItemResource` — one item document

Wraps an `ItemDAO` and a `Supplier<Item>`:

- `value()` simply returns the supplier; it does **not** query the DAO.
- `create()` saves `item.get()`.
- `destroy()` deletes `value().get()` from the item store.
- `merge(toMerge)` saves `new Item(value().get(), toMerge.quantity())` — only
  the quantity is taken from the incoming item; id, itemId and unitPrice come
  from the existing one. `ItemsController.updateItem` relies on this.

## `FoundItem` — lookup by `itemId`

`FoundItem(Supplier<List<Item>> items, Supplier<Item> probe)` searches the list
for the first element equal to the probe (by `itemId`):

- `get()` returns it or throws `IllegalArgumentException("Cannot find item in basket")`.
- `hasItem()` returns a boolean and logs the outcome.

Both re-evaluate the `items` supplier, so each call re-queries the basket.

## `FirstResultOrDefault` — first element or fallback

A generic `Supplier<T>` returning `collection.stream().findFirst()` or the
fallback supplier's value. It is the only place that decides what happens when
several baskets share a `customerId`: the first returned by the query wins.

## Evaluation pitfalls

- **Eager log arguments.** Debug statements such as
  `LOG.debug("..." + newItem.get())` in `ItemsController.addToBasket` and
  `parent.get().value().get()` in `BasketContentsResource` build their strings
  regardless of log level, so suppliers with side effects (e.g.
  `ItemResource.create()`) run more than once. With MongoDB the repeated item
  save becomes an upsert of the same document because the first save assigns
  the id onto the instance.
- **Repeated reads.** Because every supplier re-reads state, a single request
  performs several DAO calls and there is no isolation between them.
- **No transactions.** The basket save and the item save are independent; a
  failure between them can leave an orphan item document or a dangling
  `@DBRef`.

## Tests

`UnitBasketResource`, `UnitBasketContentsResource`, `UnitItemResource`,
`UnitFoundItem` and `UnitFirstResultOrDefault` cover these classes directly
using `BasketDAO.Fake`, `ItemDAO.Fake` and `Resource.BasketFake`. See
[Testing Strategy](../testing/test-strategy.md).

## Related pages

- [Service Architecture Overview](overview.md)
- [MongoDB Persistence and Entities](persistence.md)
- [REST API Endpoints](../api/rest-endpoints.md)
