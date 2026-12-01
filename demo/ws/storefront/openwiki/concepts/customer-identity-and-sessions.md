---
type: concept
title: Customer identity and sessions
description: How the front-end decides which customer a request belongs to, combining the express-session id, the session's customerId, the logged_in cookie and a development-only custId query override.
tags: [concept, sessions, identity, cookies, security]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:36.868Z
sources:
  - id: openwiki-source-168026e18e00f5649d04f47e
    resource: repo://config.js
  - id: openwiki-source-467a3dea1626adf0e9ea2216
    resource: repo://helpers/index.js
  - id: openwiki-source-bd9665ceb6d4bf7bd55cad03
    resource: repo://public/js/client.js
  - id: openwiki-source-fba2d6ea3e11d3bebb374c67
    resource: repo://public/topbar.html
  - id: openwiki-source-bb9877269e5d9da268e5bffd
    resource: repo://test/helpers_test.js
generated: { by: "claude-code", at: "2026-11-30T12:14:36.868Z" }
---

# Customer identity and sessions

The front-end has two pieces of per-visitor state:

- **The server session** (`express-session`, cookie `md.sid`), created for every
  API request because `saveUninitialized` is `true`. It holds
  `req.session.customerId` once the visitor logs in or registers. The store is in
  memory or Redis depending on `SESSION_REDIS` (see
  [server composition](../architecture/server-composition.md)).
- **The `logged_in` cookie**, set by `GET /login` and `POST /register` to the
  session id with a one-hour lifetime (see
  [user accounts and authentication](../api/user-accounts-and-auth.md)). The server
  only checks whether it is present; its value is not compared to anything.

## Resolving the customer: `helpers.getCustomerId(req, env)`

Basket, address and card routes call this helper. Its decision order is:

1. **Development override** — if `env == "development"` and the request has a
   `custId` query parameter, that value is returned as-is. The source marks this
   `TODO REMOVE THIS, SECURITY RISK`: in development mode anyone can act on any
   customer's basket, addresses or cards by adding `?custId=…`. Express defaults to
   `development` when `NODE_ENV` is unset, and `make server` runs with
   `NODE_ENV=development`; the production Docker image sets `NODE_ENV=production`.
2. **Anonymous visitor** (no `logged_in` cookie) — return `req.session.id`, or throw
   `"User not logged in."` if there is no session id.
3. **Logged-in visitor** — return `req.session.customerId`.

Consequences:

- **Anonymous baskets.** Before login, basket items are stored in the baskets
  service under the session id. Login and registration call the baskets service's
  `merge` endpoint to move them to the customer id.
- **Orders are stricter.** `api/orders` does not use `getCustomerId`; it requires the
  `logged_in` cookie and reads `req.session.customerId` directly, so anonymous
  visitors cannot order or list orders.
- **Cookie and session can disagree.** If the `logged_in` cookie exists but the
  session has no `customerId` (for example the in-memory store was lost on a
  restart), the resolved customer is `undefined` and downstream URLs contain
  `undefined`. Conversely, `logout()` only deletes the cookie, so the session keeps
  its `customerId` while the visitor is treated as anonymous again.
- **Self-only profile access.** `GET /customers/:id` ignores `:id` and reads the
  session's customer.

## Browser side

- `public/topbar.html` checks `$.cookie('logged_in')`; when set it calls
  `username(cookieValue, …)` in `client.js`, which requests `customers/<value>`. The
  server answers with the session's customer, and the topbar shows
  "Logged in as First Last" plus a logout link. Otherwise the greeting and logout
  link are removed.
- `client.js` `order()` refuses to submit an order without the `logged_in` cookie.
- The cookie is set without `httpOnly`, which is what lets these scripts read it.

## Related

- [Catalogue and basket API](../api/catalogue-and-basket.md) — main consumer of
  `getCustomerId`.
- [Orders and checkout](../api/orders-and-checkout.md) — logged-in-only flow.
- The unit tests for `getCustomerId` in `test/helpers_test.js` are declared but
  pending (no implementation), so this logic is untested.
