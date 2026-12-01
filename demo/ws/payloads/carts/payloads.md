# Payload samples

Generated from the OpenWiki files only (`openwiki/`). Inventory: `service-inventory/services.json`.

## carts/carts

The inventory lists no outbound calls and no messaging for this service. `/health` and `/metrics` are skipped as ops endpoints.

### GET `/carts/{customerId}`

**accepts**: status `none`

- path params: `{"customerId": "someone"}`
- customerId is an opaque string, never validated; anonymous session ids and logged-in customer ids share the keyspace.
- evidence: openwiki/api/rest-endpoints.md#cart-endpoints--cartscontroller (repo://src/main/java/works/weave/socks/cart/controllers/CartsController.java#L22-L26)

**returns**: status `complete`, type `Cart`

- fields: `customerId` (string, model)
- HTTP 200. Cart is created and persisted if missing, so never 404.
- Cart id and items are NOT in the JSON; matches Swagger definition Getcartresponse. Clients read lines via GET /carts/{customerId}/items.
- evidence: openwiki/api/rest-endpoints.md#cart-endpoints--cartscontroller (repo://src/main/java/works/weave/socks/cart/controllers/CartsController.java#L22-L26); openwiki/architecture/persistence.md#documents

```json
{
  "customerId": "someone"
}
```

### DELETE `/carts/{customerId}`

**accepts**: status `none`

- path params: `{"customerId": "someone"}`
- Deleting a missing cart first creates it, then deletes it. Item documents are left orphaned.
- evidence: openwiki/api/rest-endpoints.md#cart-endpoints--cartscontroller

**returns**: status `unknown`

- HTTP 202; the wiki does not describe a response body.
- evidence: openwiki/api/rest-endpoints.md#cart-endpoints--cartscontroller

### GET `/carts/{customerId}/merge`

**accepts**: status `none`

- path params: `{"customerId": "customer-42"}`
- query params: `{"sessionId": "session-abc"}`
- sessionId is a required query parameter.
- GET with side effects: copies session cart lines into the customer cart (appended as-is, not combined), then deletes the session cart.
- evidence: openwiki/api/rest-endpoints.md#cart-endpoints--cartscontroller (repo://src/main/java/works/weave/socks/cart/controllers/CartsController.java#L34-L42); openwiki/domain/cart-and-item-resources.md#cartresource--lazy-creation

**returns**: status `unknown`

- HTTP 202; the wiki does not describe a response body.
- evidence: openwiki/api/rest-endpoints.md#cart-endpoints--cartscontroller (repo://src/main/java/works/weave/socks/cart/controllers/CartsController.java#L34-L42)

### GET `/carts/{customerId}/items`

**accepts**: status `none`

- path params: `{"customerId": "someone"}`
- evidence: openwiki/api/rest-endpoints.md#cart-item-endpoints--itemscontroller (repo://src/main/java/works/weave/socks/cart/controllers/ItemsController.java#L38-L42)

**returns**: status `complete`, type `List<Item>`

- fields: `[].id` (string, model), `[].itemId` (string, model), `[].quantity` (integer, model), `[].unitPrice` (number, model)
- HTTP 200. Auto-creates the cart if missing (then the list is empty).
- After a merge the same itemId may appear on more than one line.
- evidence: openwiki/api/rest-endpoints.md#cart-item-endpoints--itemscontroller (repo://src/main/java/works/weave/socks/cart/controllers/ItemsController.java#L38-L42); openwiki/architecture/persistence.md#documents (repo://src/main/java/works/weave/socks/cart/entities/Item.java); openwiki/api/rest-endpoints.md#cart-item-endpoints--itemscontroller

```json
[
  {
    "id": "5f1c2b3a4d5e6f7a8b9c0d1e",
    "itemId": "sock-1",
    "quantity": 1,
    "unitPrice": 9.5
  }
]
```

### GET `/carts/{customerId}/items/{itemId}`

**accepts**: status `none`

- path params: `{"customerId": "someone", "itemId": "sock-1"}`
- itemId is the product itemId (matched via Item.equals on itemId), not the Mongo id. Ids may contain dots (.* regex).
- evidence: openwiki/api/rest-endpoints.md#cart-item-endpoints--itemscontroller (repo://src/main/java/works/weave/socks/cart/controllers/ItemsController.java#L32-L36)

**returns**: status `complete`, type `Item`

- fields: `id` (string, model), `itemId` (string, model), `quantity` (integer, model), `unitPrice` (number, model)
- HTTP 200. Unknown itemId gives HTTP 500 (FoundItem IllegalArgumentException 'Cannot find item in cart'), not 404.
- evidence: openwiki/api/rest-endpoints.md#cart-item-endpoints--itemscontroller (repo://src/main/java/works/weave/socks/cart/controllers/ItemsController.java#L32-L36); openwiki/architecture/persistence.md#documents (repo://src/main/java/works/weave/socks/cart/entities/Item.java); openwiki/api/rest-endpoints.md#cart-item-endpoints--itemscontroller

```json
{
  "id": "5f1c2b3a4d5e6f7a8b9c0d1e",
  "itemId": "sock-1",
  "quantity": 1,
  "unitPrice": 9.5
}
```

### POST `/carts/{customerId}/items`

**accepts**: status `complete`, type `Item`

- path params: `{"customerId": "someone"}`
- fields: `itemId` (string, example, required), `quantity` (integer, model), `unitPrice` (number, example), `id` (string, model)
- Quickstart curl example body: {"itemId":"sock-1","unitPrice":9.5}.
- Receiver ignores posted quantity on the increment path.
- Receiver adds a Mongo id on save.
- evidence: openwiki/api/rest-endpoints.md#cart-item-endpoints--itemscontroller (repo://src/main/java/works/weave/socks/cart/controllers/ItemsController.java#L44-L60); openwiki/quickstart.md#build-run-check; openwiki/architecture/persistence.md#documents (repo://src/main/java/works/weave/socks/cart/entities/Item.java)

```json
{
  "itemId": "sock-1",
  "quantity": 1,
  "unitPrice": 9.5
}
```

**returns**: status `complete`, type `Item`

- fields: `id` (string, model), `itemId` (string, model), `quantity` (integer, model), `unitPrice` (number, model)
- HTTP 201. New line: request body echoed back. Existing line: updated item (quantity + 1) returned.
- evidence: openwiki/api/rest-endpoints.md#cart-item-endpoints--itemscontroller (repo://src/main/java/works/weave/socks/cart/controllers/ItemsController.java#L44-L60); openwiki/domain/cart-and-item-resources.md#end-to-end-behaviors

```json
{
  "id": "5f1c2b3a4d5e6f7a8b9c0d1e",
  "itemId": "sock-1",
  "quantity": 1,
  "unitPrice": 9.5
}
```

### PATCH `/carts/{customerId}/items`

**accepts**: status `complete`, type `Item`

- path params: `{"customerId": "someone"}`
- fields: `itemId` (string, model), `quantity` (integer, model)
- Only itemId and quantity are read; any id/unitPrice sent is ignored (ItemResource.merge keeps stored id and unitPrice).
- Body type taken as Item: the wiki speaks of 'the body's itemId' and 'the body's quantity', and ItemResource.merge takes an Item.
- evidence: openwiki/api/rest-endpoints.md#cart-item-endpoints--itemscontroller (repo://src/main/java/works/weave/socks/cart/controllers/ItemsController.java#L75-L82); openwiki/domain/cart-and-item-resources.md#itemresource

```json
{
  "itemId": "sock-1",
  "quantity": 3
}
```

**returns**: status `unknown`

- HTTP 202; the wiki does not describe a response body.
- Swagger spec documents 200; controller returns 202; Dredd skips this transaction.
- evidence: openwiki/api/rest-endpoints.md#cart-item-endpoints--itemscontroller (repo://src/main/java/works/weave/socks/cart/controllers/ItemsController.java#L75-L82)

### DELETE `/carts/{customerId}/items/{itemId}`

**accepts**: status `none`

- path params: `{"customerId": "someone", "itemId": "sock-1"}`
- Unknown itemId gives HTTP 500.
- evidence: openwiki/api/rest-endpoints.md#cart-item-endpoints--itemscontroller (repo://src/main/java/works/weave/socks/cart/controllers/ItemsController.java#L62-L73)

**returns**: status `unknown`

- HTTP 202; the wiki does not describe a response body.
- evidence: openwiki/api/rest-endpoints.md#cart-item-endpoints--itemscontroller (repo://src/main/java/works/weave/socks/cart/controllers/ItemsController.java#L62-L73)

### GET `/items/{path}`

**accepts**: status `none`

- path params: `{"path": "5f1c2b3a4d5e6f7a8b9c0d1e"}`
- Exact Spring Data REST paths and methods are not stated by the wiki.
- evidence: openwiki/api/rest-endpoints.md#operational-endpoints (repo://src/main/java/works/weave/socks/cart/repositories/ItemRepository.java#L7-L9)

**returns**: status `type-only`, type `Item (Spring Data REST resource)`

- Exposes the raw item collection. HAL browser is on the classpath, but the wiki does not name the HAL or paging envelope fields, so no body is given. Underlying Item fields: id, itemId, quantity, unitPrice.
- evidence: openwiki/api/rest-endpoints.md#operational-endpoints; openwiki/architecture/overview.md#key-dependencies-pomxml

## Open questions

- carts GET /items/{path} (Spring Data REST): which methods and paths are exported, and what the HAL/paging envelope looks like (including whether Item.id is exposed or only appears as a self link). The wiki is silent.
- carts DELETE /carts/{customerId}, GET merge, PATCH items and DELETE items/{itemId} return 202: is there any response body? The wiki is silent.
- carts POST /carts/{customerId}/items: does the 201 echo of a newly added line include the Mongo-generated id? The wiki only says the request body is echoed.
- carts PATCH /carts/{customerId}/items: the wiki does not name the request DTO explicitly; taken as Item.
- carts: the wiki does not state Item's Jackson naming rules beyond 'Item JSON fields are id, itemId, quantity and unitPrice'; field names are kept as written.
