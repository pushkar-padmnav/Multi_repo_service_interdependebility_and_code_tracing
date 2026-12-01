---
type: api-reference
title: User accounts and authentication API
description: Login, registration, basket merging and customer/address/card proxy routes implemented in api/user/index.js, including how the logged_in cookie is issued and which routes are test-only.
tags: [api, user, authentication, login, register, customers]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:36.868Z
sources:
  - id: openwiki-source-119c9edc5cd9b86f8748ce43
    resource: repo://api/user/index.js
  - id: openwiki-source-bd9665ceb6d4bf7bd55cad03
    resource: repo://public/js/client.js
generated: { by: "claude-code", at: "2026-11-30T12:14:36.868Z" }
---

# User accounts and authentication API

`api/user/index.js` is the Express sub-app that fronts the `user` microservice
(`customersUrl`, `addressUrl`, `cardsUrl`, `loginUrl`, `registerUrl` from
[backend service endpoints](../architecture/backend-service-endpoints.md)). It owns
the only code paths that set `req.session.customerId` and issue the `logged_in`
cookie. How that identity is consumed elsewhere is described in
[customer identity and sessions](../concepts/customer-identity-and-sessions.md).

## Login: `GET /login`

1. The browser (`login()` in `public/js/client.js`) sends a synchronous `GET login`
   with an `Authorization: Basic base64(username:password)` header.
2. The server forwards that header unchanged to `user/login`. On a `200` with a
   non-empty body it parses `user.id` and stores it as `req.session.customerId`.
   Any other status ends the waterfall with an error and the client gets **401**.
3. It then calls `GET baskets/<customerId>/merge?sessionId=<sessionId>` so items
   added anonymously (keyed by session id) move into the customer's basket. A merge
   failure is only logged; login still succeeds.
4. On success it sets the `logged_in` cookie to the **session id** with
   `maxAge: 3600000` (one hour) and responds `200 "Cookie is set"`. The browser
   shows a success message and reloads after 1.5 s.

## Registration: `POST /register`

`register()` in `client.js` posts `{username, password, email, firstName, lastName}`
as JSON. The server forwards the body to `user/register`; on `200` with a body that
has no `error` field it stores `body.id` as `req.session.customerId`, merges the
anonymous basket exactly as login does, sets the same `logged_in` cookie and responds
`200 {id}`.

Differences from login: an `error` in the registration response, a non-200 status,
**or a basket-merge failure** all end with an empty **500** response.

## Logout

There is no server logout route. `logout()` in `client.js` removes the `logged_in`
cookie and reloads. The server session (and its `customerId`) remains, but routes
that check the cookie treat the visitor as anonymous again.

## Customer data routes

| Route | Behaviour |
| --- | --- |
| `GET /customers/:id` | Proxies `customers/<req.session.customerId>`; the `:id` path parameter is **ignored**, so a user can only read their own record. The topbar uses this to show "Logged in as First Last". |
| `GET /customers`, `GET /addresses`, `GET /cards` | Unfiltered list proxies to the user service. |
| `GET /cards/:id` | Proxies a single card by id. |
| `GET /card` | Reads `customers/<custId>/cards` and returns only `{number: <last 4 digits>}` of the first card, or `{status_code: 500}` if none. |
| `GET /address` | Reads `customers/<custId>/addresses` and returns the first address, or `{status_code: 500}` if none. |
| `POST /addresses`, `POST /cards` | Set `req.body.userID` from `getCustomerId` and forward the body to the user service; respond `200` with the downstream JSON. |

`GET /card`, `GET /address`, `POST /addresses` and `POST /cards` resolve the customer
with `helpers.getCustomerId`, so they also work for anonymous sessions (keyed by
session id). The "no data" case is signalled in the body (`status_code: 500`) with
HTTP 200; `basket.html` checks this to decide whether checkout is allowed (see
[orders and checkout](./orders-and-checkout.md)).

## Test-only routes

Comments mark these as "TO BE USED FOR TESTING ONLY": `POST /customers`,
`DELETE /customers/:id`, `DELETE /addresses/:id` and `DELETE /cards/:id`. They proxy
directly to the user service without any authentication check, so they are
reachable by any client of the front-end.

## Error behaviour

- Transport errors are passed to `next(err)` and rendered by
  `helpers.errorHandler`.
- Handlers that `JSON.parse` downstream bodies (`/card`, `/address`, login) will
  throw on non-JSON responses.
- Successful proxy responses are written with `helpers.respondSuccessBody`, i.e.
  status `200` regardless of the downstream status.
