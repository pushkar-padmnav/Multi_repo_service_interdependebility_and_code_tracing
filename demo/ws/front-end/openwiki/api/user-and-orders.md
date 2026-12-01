---
type: api-reference
title: User, address, card and order API
description: Front-end routes that proxy the user service (login, register, customers, addresses, cards) and orchestrate order listing and order creation against the orders service.
tags: [api, user, orders, login, checkout, express]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:33:13.254Z
sources:
  - id: openwiki-source-08934308a004b762ae24009f
    resource: repo://api/orders/index.js
  - id: openwiki-source-119c9edc5cd9b86f8748ce43
    resource: repo://api/user/index.js
generated: { by: "claude-code", at: "2026-12-01T12:33:13.254Z" }
---

# User, address, card and order API

Two Express sub-apps handle account and checkout traffic:

- `api/user/index.js` — proxies the `user` service (`/customers`, `/addresses`,
  `/cards`, `/login`, `/register`) and establishes the logged-in session.
- `api/orders/index.js` — lists orders and builds new orders from data held by
  the user and carts services.

Base URLs are resolved in `api/endpoints.js`; identity resolution is covered in
[Sessions and customer identity](../architecture/sessions-and-identity.md).

## User service routes

| Route | Behavior |
|---|---|
| `GET /customers/:id` | Proxies `user/customers/<session customerId>`. The `:id` path parameter is **ignored**; the session's customer id is used instead. |
| `GET /customers`, `/addresses`, `/cards` | Plain proxies to the corresponding user-service collections. |
| `GET /cards/:id` | Proxies `user/cards/<id>`. |
| `GET /card` | Fetches `customers/<custId>/cards`, returns `{number: <last 4 digits>}` of the first card, or `{"status_code": 500}` (with HTTP 200) if none. |
| `GET /address` | Fetches `customers/<custId>/addresses`, returns the first address or `{"status_code": 500}` (HTTP 200). |
| `POST /addresses`, `POST /cards` | Sets `req.body.userID = getCustomerId(...)` and POSTs the body to the user service. |
| `POST /customers` | Creates a customer (marked "for testing only"). |
| `DELETE /customers/:id`, `/addresses/:id`, `/cards/:id` | Deletes upstream (marked "for testing only"). |

`GET /card` deliberately trims the card number so only the last four digits
reach the browser.

## Login and registration

Both flows are `async.waterfall`s that end by setting a `logged_in` cookie
whose value is the session id (`maxAge` one hour).

**`GET /login`**

1. Forwards the browser's `Authorization` header (HTTP Basic, built by
   `client.js`) to `user/login`.
2. On 200 with a body, stores `user.id` from the response in
   `req.session.customerId`. Any other result fails the waterfall.
3. Calls `GET carts/<custId>/merge?sessionId=<session id>` so the anonymous
   session cart is merged into the customer's cart. A merge error is only
   logged — it does **not** block login.
4. Responds 200 `Cookie is set`; on failure responds **401**.

**`POST /register`**

1. POSTs the JSON body to `user/register`. A 200 with a body containing
   `error` fails; otherwise `body.id` becomes `req.session.customerId`.
2. Merges carts the same way, but here a merge error **fails** the request.
3. Responds 200 with `{id: custId}` and the cookie; on any failure responds
   **500** with an empty body.

## Orders (`api/orders/index.js`)

Both main order routes require the `logged_in` cookie and throw
`Error("User not logged in.")` (→ 500 via the error handler) without it. They
use `req.session.customerId` directly rather than `getCustomerId`.

**`GET /orders`** queries
`orders/orders/search/customerId?sort=date&custId=<id>` and returns
`_embedded.customerOrders` as JSON with status **201**. A 404 from the orders
service is treated as "no orders" and returns `[]`.

**`GET /orders/*`** pipes any other orders path straight through.

**`POST /orders`** assembles an order of HAL links and posts it:

1. `GET user/customers/<custId>` → read `_links.customer`, `_links.addresses`,
   `_links.cards`.
2. In parallel, fetch the addresses and cards links and take the first
   address's and first card's `self` href (left `null` if absent).
3. `POST orders/orders` with
   `{customer, address, card, items: carts/<custId>/items}`.
4. Forward the orders service's status and body to the browser.

The order therefore references the cart by URL; the orders service, not the
front-end, reads cart items and handles payment/shipping. The storefront
treats 201 as success and then deletes the cart; a 406 response's `message`
is shown to the user (see [Static storefront](../frontend/storefront.md)).
