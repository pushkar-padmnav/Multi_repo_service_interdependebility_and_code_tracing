---
type: component
title: Static storefront
description: The jQuery/Bootstrap storefront under public/ — how pages are assembled from HTML partials, how client.js and inline scripts call the front-end API, and how login, cart and checkout work in the browser.
tags: [frontend, jquery, bootstrap, html, ui, checkout]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:33:13.254Z
sources:
  - id: openwiki-source-e42e1922b9eb4cae2fadc069
    resource: repo://public/basket.html
  - id: openwiki-source-27d64d56ff0d193e226a36c1
    resource: repo://public/category.html
  - id: openwiki-source-d85db9feecf57beff619c54b
    resource: repo://public/index.html
  - id: openwiki-source-bd9665ceb6d4bf7bd55cad03
    resource: repo://public/js/client.js
  - id: openwiki-source-151ae09232368df3d83a7ac4
    resource: repo://public/navbar.html
  - id: openwiki-source-fba2d6ea3e11d3bebb374c67
    resource: repo://public/topbar.html
generated: { by: "claude-code", at: "2026-12-01T12:33:13.254Z" }
---

# Static storefront

`public/` is a static, server-agnostic web shop served by
`express.static("public")` in `server.js`. There is no build step,
templating or bundler: each page is plain HTML plus jQuery, and all dynamic
content is fetched from the front-end's own API after the page loads.

## Page composition

Every page:

1. Loads the same script stack: jQuery 1.11, Bootstrap, `jquery.cookie`,
   waypoints, modernizr, hover-dropdown, owl carousel, `front.js` (theme
   animations/carousels/gallery), `jquery.query-object` and `client.js`.
2. Calls `$.ajaxSetup({contentType: "application/json; charset=utf-8"})` so
   POST bodies are sent as JSON (the server only installs `bodyParser.json()`).
3. Injects shared partials: `$("#topbar").load("topbar.html")`,
   `$("#navbar").load("navbar.html")`, `$("#footer").load("footer.html")`.

The partials carry their own scripts:

- `topbar.html` shows Login/Register or the logged-in user's name. It calls
  `username($.cookie('logged_in'))`, i.e. `GET /customers/<session id>`;
  this works because the server ignores the path id and uses the session's
  customer id.
- `navbar.html` renders the mini-cart by calling `GET /cart` and then
  `GET /catalogue/<itemId>` for each item.

## Pages and the API calls they make

| Page | Data calls |
|---|---|
| `index.html` | `GET /catalogue?size=5` for featured products |
| `category.html` | `GET /catalogue/size?tags=`, `GET /tags`, `GET /catalogue?page&size&tags` (paging/filtering via query string helpers `setNewPage`, `setNewPageSize`, `setNewTags`, `resetTags`) |
| `detail.html` | `GET /catalogue/<id>`, then related items `GET /catalogue?sort=id&size=3&tags=<first tag>` |
| `basket.html` | `GET /cart` + per-item catalogue lookups, `GET /card`, `GET /address`, `DELETE /cart/<id>`, quantity updates via `updateToCart`; adds a fixed 4.99 shipping charge to the displayed total |
| `customer-orders.html` | `GET /orders` |
| `customer-order.html` | an order URL via `GET /orders/...` and catalogue lookups for its items |
| `checkout1-4.html`, `customer-account.html`, `customer-wishlist.html`, `register.html` | Mostly static template pages with the shared partials |

Product images come from `/catalogue/images/...`, which the server streams
from the catalogue service.

## `client.js` actions

| Function | Request | Notes |
|---|---|---|
| `login()` | `GET login` with `Authorization: Basic base64(user:pass)` | Synchronous AJAX; reloads after 1.5 s on success. |
| `register()` | `POST register` (username, password, email, first/last name) | Logs in on success. |
| `logout()` | — | Removes the `logged_in` cookie and reloads; nothing is sent to the server. |
| `addToCart(id)` | `POST cart` `{id}` | Price is never sent; the server looks it up. |
| `updateToCart(id, qty, next)` | `POST cart/update` `{id, quantity}` | |
| `deleteCart()` | `DELETE cart` | |
| `address()` / `card()` | `POST addresses` / `POST cards` | Card sends `longNum`, `expires`, `ccv`. |
| `order()` | `POST orders` | Refuses client-side without the `logged_in` cookie. On HTTP 201 shows "Order placed." and calls `deleteCart()`; on 406 shows the server's `message`. |

The browser decides "logged in" purely by the presence of the `logged_in`
cookie, mirroring the server's checks (see
[Sessions and customer identity](../architecture/sessions-and-identity.md)).

## Notes for changes

- `main.js` is an empty browserify bundle; real client logic is in
  `client.js` and inline `<script>` blocks.
- Most HTML is concatenated into strings with jQuery; catalogue fields such
  as names and image URLs are inserted without escaping.
- The CasperJS e2e tests drive these pages by visible labels ("Login",
  "Catalogue", "Add to cart", "1 item(s) in cart"), so renaming UI text can
  break them (see [Test suites](../testing/test-suites.md)).
