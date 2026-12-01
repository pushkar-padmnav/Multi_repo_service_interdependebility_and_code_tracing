---
type: frontend
title: Static storefront UI
description: Structure of the jQuery and Bootstrap static storefront in public/, how pages share the topbar, navbar and footer partials, the helpers in client.js, and which front-end API routes each page calls.
tags: [frontend, jquery, bootstrap, static-site, ui]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:36.868Z
sources:
  - id: openwiki-source-e42e1922b9eb4cae2fadc069
    resource: repo://public/basket.html
  - id: openwiki-source-27d64d56ff0d193e226a36c1
    resource: repo://public/category.html
  - id: openwiki-source-5d7a61313c4ceb7685f750e9
    resource: repo://public/detail.html
  - id: openwiki-source-d85db9feecf57beff619c54b
    resource: repo://public/index.html
  - id: openwiki-source-bd9665ceb6d4bf7bd55cad03
    resource: repo://public/js/client.js
  - id: openwiki-source-151ae09232368df3d83a7ac4
    resource: repo://public/navbar.html
generated: { by: "claude-code", at: "2026-11-30T12:14:36.868Z" }
---

# Static storefront UI

The UI is a set of static HTML pages in `public/`, served by `express.static` (see
[server composition](../architecture/server-composition.md)). There is no build
step, bundler or templating: each page includes jQuery 1.11, Bootstrap, a few
plugins and `js/client.js`, and renders data on the client by calling the
front-end's own JSON API with relative or root-relative URLs.

## Page skeleton

Every page follows the same pattern in a `$(document).ready` block:

1. `$.ajaxSetup({contentType: "application/json; charset=utf-8"})` so `$.ajax`
   bodies built with `JSON.stringify` are parsed by `bodyParser.json()` on the
   server.
2. Load shared partials with `$("#topbar").load("topbar.html")`,
   `$("#navbar").load("navbar.html")` and `$("#footer").load("footer.html")`.
3. Fetch page data with `$.getJSON` and build DOM by string concatenation.

The partials carry their own scripts:

- **`topbar.html`** — login and registration modals (buttons call `login()` /
  `register()`), the logout link (`logout()`), and the "Logged in as …" greeting
  driven by the `logged_in` cookie (see
  [customer identity and sessions](../concepts/customer-identity-and-sessions.md)).
- **`navbar.html`** — hides the account tab without a `logged_in` cookie, shows
  "N item(s) in basket" from `/basket` (removing the basket overview if that call
  fails) and highlights the active tab from the URL.
- **`footer.html`** — static content.

`js/front.js` holds theme behaviour (carousels, animations, equal-height
alignment); `js/main.js` is an empty browserify bundle.

## Pages and the API routes they use

| Page | Data calls | Purpose |
| --- | --- | --- |
| `index.html` | `GET /inventory?size=5` | Home page with a carousel and a few products. |
| `category.html` | `GET /inventory/size?tags=`, `GET /tags`, `GET /inventory?page&size&tags` | Catalogue listing with pagination, page-size buttons and tag filters, all driven by the URL query string via `jquery.query-object`. |
| `detail.html?id=` | `GET /inventory/<id>`, `GET /inventory?sort=id&size=3&tags=<first tag>` | Product detail, "Add to basket" button and related products. |
| `basket.html` | `GET /basket`, `GET /inventory/<itemId>` per line, `GET /card`, `GET /address`, `GET /inventory?size=3`; `DELETE /basket/<id>`, `POST /basket/update`, `POST /addresses`, `POST /cards`, `POST /orders` | Basket, address/card capture and checkout. |
| `customer-orders.html` | `GET /orders` | Order history. |
| `customer-order.html?order=` | `GET /orders/<id>`, `GET /inventory/<itemId>` | Single order detail. |

`checkout1-4.html`, `customer-account.html`, `customer-wishlist.html` and
`register.html` are static theme pages with no API calls; real checkout happens on
`basket.html` (see [orders and checkout](../api/orders-and-checkout.md)).

## `js/client.js` helpers

| Function | Call | Notes |
| --- | --- | --- |
| `login()` | `GET login` with Basic auth header | Synchronous; reloads after 1.5 s on success. |
| `register()` | `POST register` JSON | Synchronous; reloads on success. |
| `logout()` | — | Removes the `logged_in` cookie and reloads. |
| `addToBasket(id)` | `POST basket` `{id}` | Reloads on success. |
| `updateToBasket(id, qty, next)` | `POST basket/update` | Calls `next` on success or failure so `basket.html` can chain updates. |
| `deleteBasket()` | `DELETE basket` | Called after a successful order. |
| `order()` | `POST orders` | Requires `logged_in` cookie; success only on 201. |
| `username(id, cb)` | `GET customers/<id>` | Returns "First Last" or `undefined`. |
| `address()`, `card()` | `POST addresses`, `POST cards` | Read form fields, reload on success. |
| `setNewPage`, `setNewPageSize`, `setNewTags`, `resetTags` | — | Rewrite the query string for `category.html`. |

Totals shown in the basket and order pages are computed in the browser from
inventory prices, with a hard-coded `4.99` dispatch charge.

## Caveats

- Several calls use `async: false` (login, register, order, address, card).
- HTML is built by concatenating server data into strings without escaping.
- `index.html` includes `client.js` twice.

## Tests

The CasperJS e2e suites (`test/e2e/*_test.js`) drive these pages through PhantomJS:
homepage, login, inventory, basket and checkout. See
[test strategy](../testing/test-strategy.md).
