---
type: api-reference
title: Catalogue and basket API
description: How the front-end proxies catalogue (/inventory, /tags) requests to the inventory service and translates /basket requests into calls on the baskets service, including price lookup, expected statuses and failure behaviour.
tags: [api, inventory, basket, proxy, express]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:36.868Z
sources:
  - id: openwiki-source-3fd2e5c7d73d1847a9800d71
    resource: repo://api/basket/index.js
  - id: openwiki-source-2d38c94f3ebe0191600b4450
    resource: repo://api/inventory/index.js
  - id: openwiki-source-467a3dea1626adf0e9ea2216
    resource: repo://helpers/index.js
generated: { by: "claude-code", at: "2026-11-30T12:14:36.868Z" }
---

# Catalogue and basket API

The front-end server is a thin backend-for-frontend (BFF). Two Express sub-apps,
`api/inventory/index.js` and `api/basket/index.js`, are mounted by `server.js` and
forward browser requests to the `inventory` and `baskets` microservices whose base
URLs come from [backend service endpoints](../architecture/backend-service-endpoints.md).

## Catalogue routes (`api/inventory/index.js`)

| Route | Behaviour |
| --- | --- |
| `GET /inventory/images*` | Streams the image from `inventoryUrl + req.url` straight into the response with `request.get(url).pipe(res)`; a request error is passed to `next`. |
| `GET /inventory*` | Buffers the downstream body via `helpers.simpleHttpRequest` and always answers `200` with that body. |
| `GET /tags` | Same buffered proxy against `tagsUrl` (`http://inventory/tags`). |

Key points:

- **Route order matters.** The images route is registered before the generic
  `/inventory*` wildcard so images are streamed rather than buffered.
- **Pass-through URLs.** The full original URL, including the query string, is
  appended to the inventory base URL. The UI relies on this for paging and
  filtering: `category.html` calls `/inventory/size?tags=…` for totals and
  `/inventory?page=…&size=…&tags=…` for a page of products, and `detail.html`
  calls `/inventory/<id>`.
- **Status flattening.** `simpleHttpRequest` responds with `200` regardless of the
  downstream status code; only transport errors reach the error handler. A 404 from
  inventory therefore appears to the browser as a 200 with the downstream body.

## Basket routes (`api/basket/index.js`)

Every basket route first resolves the customer with
`helpers.getCustomerId(req, app.get("env"))` (see
[customer identity and sessions](../concepts/customer-identity-and-sessions.md)), so
anonymous visitors get a basket keyed by their session id and logged-in users a
basket keyed by their customer id.

| Route | Downstream call | Response |
| --- | --- | --- |
| `GET /basket` | `GET baskets/<custId>/items` | Downstream status and body relayed. |
| `DELETE /basket` | `DELETE baskets/<custId>` | Downstream status, empty body. |
| `DELETE /basket/:id` | `DELETE baskets/<custId>/items/<id>` | Downstream status, empty body. |
| `POST /basket` `{id}` | `GET inventory/inventory/<id>`, then `POST baskets/<custId>/items` `{itemId, unitPrice}` | `201` on success. |
| `POST /basket/update` `{id, quantity}` | `GET inventory/inventory/<id>`, then `PATCH baskets/<custId>/items` `{itemId, quantity, unitPrice}` | `202` on success. |

### Server-side pricing

Add and update never trust a price from the browser. Both use an `async.waterfall`
whose first step fetches the item from the inventory service and whose second step
sends `item.id` and `item.price` as `itemId`/`unitPrice` to the baskets service.
The browser only sends the item id (and quantity for updates).

### Status expectations and failure behaviour

- `POST /basket` treats any downstream status other than `201` as a failure and
  calls `next(new Error("Unable to add to basket. Status code: …"))`;
  `POST /basket/update` does the same for anything other than `202`.
- Missing `id` (or `quantity` for update) produces an error. The handlers call
  `next(err, 400)`, but Express ignores the second argument, so the shared
  `helpers.errorHandler` responds `500` because the error has no `status`.
- In the price-lookup step `JSON.parse(body)` is evaluated before the waterfall
  callback is invoked, so a transport error (undefined body) or a non-JSON
  inventory response throws inside the `request` callback instead of being routed
  to `next`.
- Errors routed through `next` are rendered by `helpers.errorHandler` as
  `{message, error}` JSON with `err.status || 500`.

## Browser consumers

- `public/js/client.js` `addToBasket(id)` posts `{"id": id}` to `basket` and
  reloads the page on success; `updateToBasket(id, quantity, next)` posts to
  `basket/update`.
- `public/basket.html` loads `/basket`, then fetches `/inventory/<itemId>` for each
  line to render name, image and price, computes totals client-side (with a fixed
  `4.99` dispatch charge), deletes lines through `DELETE basket/<id>` and
  serialises quantity updates by chaining `updateToBasket` calls row by row.
- `public/navbar.html` also reads `/basket` to show the "N item(s) in basket"
  summary.

See [static storefront UI](../frontend/static-storefront-ui.md) for page details and
[orders and checkout](./orders-and-checkout.md) for how the basket becomes an order.
