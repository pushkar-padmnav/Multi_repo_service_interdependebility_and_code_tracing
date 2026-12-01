---
type: concept
title: Sessions and customer identity
description: How the front-end tracks visitors with express-session (in-memory or Redis), the logged_in cookie, how getCustomerId picks the cart/customer key, and how anonymous carts are merged on login or registration.
tags: [sessions, authentication, identity, redis, cookies, cart]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:33:13.254Z
sources:
  - id: openwiki-source-119c9edc5cd9b86f8748ce43
    resource: repo://api/user/index.js
  - id: openwiki-source-168026e18e00f5649d04f47e
    resource: repo://config.js
  - id: openwiki-source-467a3dea1626adf0e9ea2216
    resource: repo://helpers/index.js
  - id: openwiki-source-bd9665ceb6d4bf7bd55cad03
    resource: repo://public/js/client.js
  - id: openwiki-source-c6ca9bf34f466f7e7e626c95
    resource: repo://server.js
generated: { by: "claude-code", at: "2026-12-01T12:33:13.254Z" }
---

# Sessions and customer identity

The front-end's only server-side state is the HTTP session. It is used to
remember which customer a browser belongs to, and to give anonymous visitors
a stable cart key.

## Session store

`config.js` defines two `express-session` configurations, both with cookie
name `md.sid`, a hard-coded secret (`'sooper secret'`), `resave: false` and
`saveUninitialized: true`:

- `session` — default in-memory store. Sessions are lost on restart and are
  not shared across replicas.
- `session_redis` — a `connect-redis` store pointing at host `session-db`.

`server.js` chooses `session_redis` when the `SESSION_REDIS` environment
variable is set; otherwise the local store is used. Running multiple
front-end replicas therefore requires `SESSION_REDIS`.

`saveUninitialized: true` means every API request that reaches the session
middleware gets a session id, which is what lets guests have carts. Static
files are served before the session middleware and do not create sessions.

## Two identifiers

| Value | Where it lives | Meaning |
|---|---|---|
| `req.session.id` | session (cookie `md.sid`) | Per-browser id; used as the cart key for anonymous visitors. |
| `req.session.customerId` | session | User-service customer id, set by `/login` or `/register`. |
| `logged_in` cookie | browser cookie, 1 h | Set to the session id on login/register. Its *presence* signals "logged in". |

The `logged_in` cookie is a client-visible flag only; the customer id itself
is never sent to the browser in the cookie. Logout is purely client-side:
`client.js` `logout()` removes the `logged_in` cookie and reloads; the
session (and its `customerId`) is not destroyed on the server.

## `helpers.getCustomerId(req, env)`

Used by the cart routes and by `/card`, `/address`, `POST /addresses`,
`POST /cards`:

1. If `env == "development"` and `?custId=` is present, return it (a
   debugging back door flagged in source as a security risk — never run
   production with `NODE_ENV=development`).
2. If there is no `logged_in` cookie: return `req.session.id`, or throw
   `Error("User not logged in.")` if there is no session id.
3. Otherwise return `req.session.customerId`.

The order routes bypass this helper: they require the `logged_in` cookie and
read `req.session.customerId` directly (see
[User, address, card and order API](../api/user-and-orders.md)).

## Anonymous cart → customer cart

Because guests' carts are keyed by session id, logging in must move items to
the customer's cart. Both `/login` and `/register`, after storing the
customer id in the session, call:

```
GET http://carts/carts/<customerId>/merge?sessionId=<session id>
```

The carts service performs the merge. For login a merge failure is only
logged; for registration it fails the request with 500.

## Edge cases

- If the `logged_in` cookie survives but the server session was lost (e.g.
  in-memory store after a restart), `getCustomerId` returns `undefined` and
  cart URLs become `carts/undefined/...`.
- `helpers.sessionMiddleware` (intended to clear `customerId` when the
  cookie is missing) has an error-middleware signature and does not run on
  normal requests; see [Server architecture](overview.md).
