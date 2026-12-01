---
type: api-reference
title: Catalogue and cart proxy API
description: The front-end's catalogue, tags and cart HTTP routes, how they proxy to the catalogue and carts microservices, and how add/update cart flows look up prices from the catalogue first.
tags: [api, catalogue, cart, proxy, express]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:33:13.254Z
sources:
  - id: openwiki-source-1e6bd4006170491eb70a299a
    resource: repo://api/cart/index.js
  - id: openwiki-source-24daca6a75205cf4f456b185
    resource: repo://api/catalogue/index.js
  - id: openwiki-source-467a3dea1626adf0e9ea2216
    resource: repo://helpers/index.js
generated: { by: "claude-code", at: "2026-12-01T12:33:13.254Z" }
---

# Catalogue and cart proxy API

The front-end does not own product or cart data. Two Express sub-apps,
`api/catalogue/index.js` and `api/cart/index.js`, are mounted by `server.js`
and translate browser requests into calls to the `catalogue` and `carts`
microservices. Their base URLs come from `api/endpoints.js` (see
[Server architecture](../architecture/overview.md)).

## Catalogue routes (`api/catalogue/index.js`)

| Route | Behavior |
|---|---|
| `GET /catalogue/images*` | Streams `catalogueUrl + req.url` straight through to the response with `request.get(url).pipe(res)`. Stream errors are passed to `next`. Used for product images. |
| `GET /catalogue*` | Proxies any other catalogue path (list, `/catalogue/size`, `/catalogue/<id>`, query strings for tags/paging) via `helpers.simpleHttpRequest`. |
| `GET /tags` | Proxies to `http://catalogue[.domain]/tags`. |

`helpers.simpleHttpRequest` always replies with **200** and the upstream body
when the upstream call does not error at the transport level — the upstream
status code is not forwarded. Only connection-level errors reach the error
handler.

Because the image route is registered first, image requests are streamed
rather than buffered.

## Cart routes (`api/cart/index.js`)

Every cart route first resolves the customer with
`helpers.getCustomerId(req, env)`. For anonymous visitors this is the session
id, so a guest gets a cart keyed by session; logged-in users get their
customer id (see [Sessions and customer identity](../architecture/sessions-and-identity.md)).

| Route | Upstream call | Response |
|---|---|---|
| `GET /cart` | `GET carts/<custId>/items` | Upstream status and body forwarded. |
| `DELETE /cart` | `DELETE carts/<custId>` | Upstream status, empty body. |
| `DELETE /cart/:id` | `DELETE carts/<custId>/items/<id>` | Upstream status, empty body. |
| `POST /cart` | catalogue lookup, then `POST carts/<custId>/items` | 201 on success. |
| `POST /cart/update` | catalogue lookup, then `PATCH carts/<custId>/items` | 202 on success. |

### Add / update flow

`POST /cart` (body `{id}`) and `POST /cart/update` (body `{id, quantity}`) use
an `async.waterfall`:

1. Fetch `catalogueUrl/catalogue/<id>` and `JSON.parse` the body.
2. Send the item to carts with the **catalogue's** price:
   - add: `POST` `{itemId, unitPrice}`
   - update: `PATCH` `{itemId, quantity: parseInt(quantity), unitPrice}`
3. If the carts status is not the expected one (201 for add, 202 for update),
   an `Error("Unable to add to cart. Status code: ...")` is passed to the error
   handler (the update route reuses the "add" wording).

The browser therefore never supplies a price; the server always takes the
unit price from the catalogue service at the time of the add/update.

### Failure behavior and quirks

- Missing `id` (or `quantity` for update) calls `next(new Error(...), 400)`.
  Express ignores the second argument and the error has no `status`, so
  `helpers.errorHandler` responds **500**, not 400.
- `getCustomerId` throws synchronously when there is no `logged_in` cookie and
  no session id; Express turns that into a 500 via the error handler.
- A non-JSON catalogue response will throw inside the request callback during
  `JSON.parse`.
- In `development` mode a `?custId=` query parameter overrides the customer id
  (flagged in source as a security risk).

## Callers

The storefront's `client.js` (`addToCart`, `updateToCart`, `deleteCart`) and
inline scripts in `basket.html` / `category.html` call these routes; see
[Static storefront](../frontend/storefront.md).
