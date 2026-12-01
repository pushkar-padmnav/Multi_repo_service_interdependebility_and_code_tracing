---
type: domain-model
title: Cart and Item Resource Model
description: The Cart and Item entities and the functional Resource/Contents abstractions that implement cart behavior — lazy cart creation, item identity by itemId, add-or-increment, removal, quantity updates and cart merging — together with their in-memory fakes.
tags: [domain, cart, item, resource-pattern, business-logic]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:31:12.377Z
sources:
  - id: openwiki-source-aa7ee7efe9e736ccfcd80ff7
    resource: repo://src/main/java/works/weave/socks/cart/action/FirstResultOrDefault.java
  - id: openwiki-source-56f617df26f26aafc335bde8
    resource: repo://src/main/java/works/weave/socks/cart/cart/CartContentsResource.java
  - id: openwiki-source-9629b159839026c2d0932c55
    resource: repo://src/main/java/works/weave/socks/cart/cart/CartDAO.java
  - id: openwiki-source-c8bf07cc9b8155ee63ceb9bb
    resource: repo://src/main/java/works/weave/socks/cart/cart/CartResource.java
  - id: openwiki-source-7c5a19d2f77da6db94afed55
    resource: repo://src/main/java/works/weave/socks/cart/controllers/ItemsController.java
  - id: openwiki-source-3b303c6775b53ca009479ed3
    resource: repo://src/main/java/works/weave/socks/cart/entities/Item.java
  - id: openwiki-source-a51d3c8f0c8de73b5eea640d
    resource: repo://src/main/java/works/weave/socks/cart/item/FoundItem.java
  - id: openwiki-source-7a780cc4c4d3afc651720a15
    resource: repo://src/main/java/works/weave/socks/cart/item/ItemResource.java
  - id: openwiki-source-158b921db353fc8703dc8923
    resource: repo://src/test/java/works/weave/socks/cart/cart/UnitCartResource.java
  - id: openwiki-source-dffaf181ab7f5b6293cd6980
    resource: repo://src/test/java/works/weave/socks/cart/controllers/UnitItemsController.java
generated: { by: "claude-code", at: "2026-12-01T12:31:12.377Z" }
---

# Cart and Item Resource Model

The business logic of the carts service lives in a small set of classes under
`works.weave.socks.cart.{entities,cart,item,action}`. Controllers construct these objects
per request (see [REST API Endpoints](../api/rest-endpoints.md)); they talk to storage only
through `CartDAO`/`ItemDAO` (see [MongoDB Persistence](../architecture/persistence.md)).

## Entities

### `Cart`

A cart belongs to one `customerId` and holds a mutable `List<Item>`. `add(item)` appends
and `remove(item)` removes the first element that `equals` the argument; both return the
cart so the result can be passed straight to `CartDAO.save`. Two carts are equal when
both `customerId` and `id` match.

### `Item` — identity is the product id

An `Item` is one cart line: a Mongo `id`, a catalogue `itemId`, `quantity` (default 1) and
`unitPrice` (default 0). **`Item.equals` compares only `itemId`.** Quantity, price and
Mongo id are ignored, which is what lets the service find "the line for product X" by
building a throwaway `new Item(itemId)` and comparing. (`hashCode` is not overridden, so
items should not be used as hash keys.)

Copy constructors express updates immutably: `new Item(item, quantity)` keeps `id`,
`itemId` and `unitPrice` but replaces the quantity; `new Item(item, id)` re-ids a line.

## Resource abstractions

| Interface | Methods | Implementations |
|---|---|---|
| `Resource<T>` | `destroy(): Runnable`, `create(): Supplier<T>`, `value(): Supplier<T>`, `merge(T): Runnable` | `CartResource`, `ItemResource`, `Resource.CartFake` |
| `HasContents<T extends Contents>` | `contents(): Supplier<T>` | `CartResource` |
| `Contents<T>` | `contents(): Supplier<List<T>>`, `add(Supplier<Item>)`, `delete(Supplier<Item>)` | `CartContentsResource` |

Every operation returns a deferred `Supplier` or `Runnable`; nothing touches the DAO until
the caller invokes `.get()` or `.run()`. Inputs are also passed as suppliers, so values
may be computed (and DAO calls repeated) each time they are read.

### `CartResource` — lazy creation

`CartResource(cartDAO, customerId).value()` returns a `FirstResultOrDefault` over
`cartDAO.findByCustomerId(customerId)`. `FirstResultOrDefault` yields the first element of
the collection, or calls a fallback supplier when it is empty. The fallback saves a new
`Cart(customerId)` and then re-runs `value()`, so **reading a cart that does not exist
creates and persists it**. If several carts share a `customerId`, the first one returned
wins.

Other operations:

- `create()` saves a fresh empty cart.
- `destroy()` deletes `value().get()` — so destroying a missing cart first creates it.
- `contents()` returns a `CartContentsResource` whose parent is this resource.
- `merge(other)` iterates `other.contents()` and runs `contents().add(item)` for each
  one. Items are **appended as-is**: lines for the same `itemId` are not combined, and
  quantities are not summed, so merging two carts that both contain a product produces two
  lines for it. The controller deletes the source cart afterwards.

### `CartContentsResource`

`add(item)` and `delete(item)` each re-read the parent cart, call `Cart.add`/`Cart.remove`
and save the whole cart through `CartDAO.save` — a read-modify-write with no concurrency
control.

### `ItemResource`

Wraps a `Supplier<Item>`: `create()` saves it via `ItemDAO.save`, `destroy()` deletes it,
`value()` returns the supplier unchanged, and `merge(newItem)` saves
`new Item(value().get(), newItem.quantity())` — i.e. it **replaces the quantity** of the
existing line while keeping its id and price.

### `FoundItem`

`FoundItem(itemsSupplier, probeSupplier)` searches a list for the first item equal to the
probe (by `itemId`). `get()` throws `IllegalArgumentException("Cannot find item in cart")`
when absent; `hasItem()` returns a boolean.

## End-to-end behaviors

**Add to cart** (`ItemsController.addToCart`): `FoundItem.hasItem()` checks the cart for
the posted `itemId`.

- Not present → `ItemResource.create()` saves the posted item, then the cart's
  `CartContentsResource.add` appends it and saves the cart. The saving supplier is read
  more than once (including by debug logging), so the item document may be saved
  repeatedly; this is idempotent once it has an id.
- Present → a copy with `quantity + 1` is built and passed to `updateItem`, which uses
  `ItemResource.merge` to overwrite the stored quantity. The posted quantity is ignored.

**Update quantity** (`PATCH`): looks up the existing line by `itemId`, then
`ItemResource.merge` sets its quantity to the request's quantity.

**Remove item**: looks up the line, deletes it from the cart (equality by `itemId`), then
deletes the item document.

## Fakes for testing

- `CartDAO.Fake` keeps carts in a `HashMap` keyed by `customerId` (so at most one cart
  per customer). Its `save` returns `Map.put`'s previous value, not the saved cart.
- `ItemDAO.Fake` keys by `itemId` and implements `findOne(id)` by scanning for a matching
  Mongo `id`.
- `Resource.CartFake` is an in-memory `Resource<Cart>` used as a parent for
  `CartContentsResource` tests; its `merge` returns `null`.

Unit tests such as `UnitCartResource`, `UnitCartContentsResource`, `UnitItemResource`,
`UnitFoundItem` and `UnitFirstResultOrDefault` pin these behaviors; see
[Testing Strategy](../testing/testing-strategy.md).
