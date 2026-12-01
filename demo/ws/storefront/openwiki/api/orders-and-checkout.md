---
type: workflow
title: Orders and checkout flow
description: End-to-end trace of placing an order from the basket page, how POST /orders assembles customer, address, card and basket links for the orders service, and how order history is listed and viewed.
tags: [api, orders, checkout, workflow, hal]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:36.868Z
sources:
  - id: openwiki-source-08934308a004b762ae24009f
    resource: repo://api/orders/index.js
  - id: openwiki-source-e42e1922b9eb4cae2fadc069
    resource: repo://public/basket.html
  - id: openwiki-source-1ed999239fccc9241c0abe36
    resource: repo://public/customer-orders.html
  - id: openwiki-source-bd9665ceb6d4bf7bd55cad03
    resource: repo://public/js/client.js
generated: { by: "claude-code", at: "2026-11-30T12:14:36.868Z" }
---

# Orders and checkout flow

Order handling lives in `api/orders/index.js`. Unlike the basket routes, order
routes require a logged-in customer and never fall back to an anonymous session.

## Checkout from the browser

1. `public/basket.html` renders the basket and keeps `#orderButton` disabled until
   the basket lines have loaded. It also calls `/card` and `/address`
   (see [user accounts](./user-accounts-and-auth.md)). If either reports nothing
   saved, the button's click handler shows "Missing dispatch or billing
   information" and blocks submission.
2. Otherwise the click handler calls `order()` from `public/js/client.js` once
   (guarded by an `orderPlaced` flag). `order()` refuses immediately if there is no
   `logged_in` cookie, then sends a synchronous `POST orders`.
3. On a `201` it shows "Order placed.", calls `deleteBasket()` (an asynchronous
   `DELETE basket`) and returns `true`, letting the surrounding
   `<form action="customer-orders.html">` submit so the user lands on the order
   history page. On a `406` it shows the `message` from the orders service.

The basket is cleared by the browser after a successful order, not by the server.

## `POST /orders` on the server

The handler throws `"User not logged in."` when the `logged_in` cookie is absent and
otherwise uses `req.session.customerId`. It then runs an `async.waterfall`:

1. **Customer lookup** — `GET user/customers/<custId>` and read the HAL links
   `_links.customer`, `_links.addresses` and `_links.cards`. An order skeleton is
   built with `customer` set to the customer link, `items` set to
   `baskets/<custId>/items`, and `address`/`card` initially `null`.
2. **Address and card in parallel** — `async.parallel` follows both links. For each,
   if the response is not a `status_code: 500` payload and has at least one
   embedded entry, the *first* address/card `_links.self.href` is used.
3. **Create order** — `POST orders/orders` with the assembled JSON. The orders
   service is responsible for reading the basket items, pricing, payment and
   shipping; the front-end only passes links.

The downstream status code and body are relayed to the browser unchanged, so the
`201`/`406` semantics seen by `order()` are defined by the orders service.

Failure notes:

- The customer lookup checks `body.status_code === 500` on the raw string body, so
  this check is effectively inert; a non-HAL customer response will throw during
  `JSON.parse` or link access.
- A missing address or card is not rejected locally; the order is sent with a
  `null` link and the orders service decides.
- Transport errors go through `next(err)` to `helpers.errorHandler` (JSON
  `{message, error}`, status `500` unless set).

## Order history

- `GET /orders` (logged-in only) queries
  `orders/orders/search/customerId?sort=date&custId=<custId>` and returns
  `_embedded.customerOrders` as JSON with status **201**. A downstream `404` is
  treated as "no orders" and returns `[]`.
- `GET /orders/*` streams any order resource from the orders service by
  appending the request URL to the orders base URL; this pipe has no error handler.
- `public/customer-orders.html` lists orders and rewrites each order's absolute
  `self` link to a relative `/orders/...` path so `customer-order.html?order=…` can
  fetch it through the front-end. `customer-order.html` then fetches
  `/inventory/<itemId>` for every line item to render names, images and totals
  (adding a fixed `4.99` dispatch charge for display).

## Tests

The CasperJS suite `test/e2e/checkout_test.js` logs in, adds an item, waits for the
checkout button to become enabled, clicks it and expects to reach "My orders". See
[test strategy](../testing/test-strategy.md).
