---
type: architecture
title: Server architecture
description: How the Node.js/Express front-end server is composed — middleware order, mounted API sub-apps, backend service URL resolution via --domain, error handling, and port configuration.
tags: [architecture, express, nodejs, middleware, configuration]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:33:13.254Z
sources:
  - id: openwiki-source-657ca6e321bc4d2ab69023af
    resource: repo://api/endpoints.js
  - id: openwiki-source-467a3dea1626adf0e9ea2216
    resource: repo://helpers/index.js
  - id: openwiki-source-c6ca9bf34f466f7e7e626c95
    resource: repo://server.js
  - id: openwiki-source-43c9a99ecb0153c3bb3fe752
    resource: repo://test/api/endpoints_test.js
  - id: openwiki-source-bb9877269e5d9da268e5bffd
    resource: repo://test/helpers_test.js
generated: { by: "claude-code", at: "2026-12-01T12:33:13.254Z" }
---

# Server architecture

The front-end is the user-facing edge of the Sock Shop microservices demo
(the README marks the repository **deprecated**). A single Node.js process,
`server.js`, does two jobs:

1. Serves the static storefront in `public/` (see [Static storefront](../frontend/storefront.md)).
2. Exposes a thin JSON/HTTP API that proxies and orchestrates the backend
   `catalogue`, `carts`, `orders` and `user` services.

It holds no business data of its own; the only server-side state is the
HTTP session (see [Sessions and customer identity](sessions-and-identity.md)).

## Request pipeline

`server.js` builds one Express app and registers middleware in this order:

| Order | Middleware | Purpose |
|---|---|---|
| 1 | `helpers.rewriteSlash` | 301-redirects any URL ending in `/` (other than `/`) to the same path without the slash; responds 400 if the target contains `//` (prevents open redirects such as `//evil.com/`). |
| 2 | `api/metrics` sub-app | Times requests and serves `GET /metrics` ([Prometheus metrics](../operations/metrics.md)). |
| 3 | `express.static("public")` | Serves HTML/JS/CSS/images. Static hits end here, before sessions are created. |
| 4 | `express-session` | Local in-memory store, or Redis when `SESSION_REDIS` is set. |
| 5 | `body-parser.json()`, `cookie-parser()` | Parse JSON bodies and cookies. |
| 6 | `helpers.sessionMiddleware` | Declared with a 4-argument `(err, req, res, next)` signature, so Express treats it as error middleware; it is not invoked on normal requests. |
| 7 | `morgan("dev")` | Request logging (only for requests that reach this point). |
| 8 | `cart`, `catalogue`, `orders`, `user` sub-apps | API routes ([catalogue & cart](../api/catalogue-and-cart.md), [user & orders](../api/user-and-orders.md)). |
| 9 | `helpers.errorHandler` | Final error handler. |

Each API module under `api/` is its own `express()` sub-application that
registers routes and is mounted with `app.use(...)` without a path prefix, so
routes are written with their full paths (e.g. `/cart`, `/orders`).

## Backend service addressing

`api/endpoints.js` computes every backend URL once at startup. Hosts are bare
service names (`catalogue`, `carts`, `orders`, `user`) resolved by container
DNS. Passing `--domain=<suffix>` on the command line appends `.<suffix>` to
each host (e.g. `http://carts.<suffix>/carts`), which supports
namespace-qualified service names. Without it the URLs are:

- `catalogueUrl` `http://catalogue`, `tagsUrl` `http://catalogue/tags`
- `cartsUrl` `http://carts/carts`
- `ordersUrl` `http://orders`
- `customersUrl`, `addressUrl`, `cardsUrl`, `loginUrl`, `registerUrl` under `http://user/...`

`server.js` also parses `--domain` into a local variable, but that value is
unused; only the `api/endpoints.js` parsing affects routing.

All outbound calls use the `request` library, typically sequenced with
`async.waterfall` / `async.parallel`.

## Response helpers and error handling

`helpers/index.js` provides:

- `respondSuccessBody`, `respondStatusBody`, `respondStatus` — write a status
  and raw body directly.
- `simpleHttpRequest(url, res, next)` — GET a URL and answer 200 with its body,
  or call `next(err)` on transport error.
- `getCustomerId(req, env)` — identity resolution.
- `errorHandler` — responds `{message, error}` with `err.status` or **500**.

Because few errors set `status`, nearly every failure surfaces to the browser
as HTTP 500. Upstream HTTP error statuses are forwarded only by routes that
explicitly use `response.statusCode` (e.g. `GET /cart`, `POST /orders`).

## Configuration

| Setting | Source | Default |
|---|---|---|
| Listen port | `PORT` env | `8079` (Docker image sets `PORT=8079`) |
| Environment | `NODE_ENV` (Express `env`) | `development`; image uses `production`. In development `?custId=` can override identity. |
| Session store | `SESSION_REDIS` env | in-memory; Redis at host `session-db` when set |
| Backend domain suffix | `--domain=` CLI arg | none |

Session settings (cookie `md.sid`, hard-coded secret) live in `config.js`.
