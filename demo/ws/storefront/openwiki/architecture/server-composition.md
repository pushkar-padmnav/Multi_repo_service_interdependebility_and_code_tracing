---
type: "Reference"
title: "Server composition and middleware pipeline"
openwiki_generated: true
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:36.868Z
sources:
  - id: openwiki-source-168026e18e00f5649d04f47e
    resource: repo://config.js
  - id: openwiki-source-467a3dea1626adf0e9ea2216
    resource: repo://helpers/index.js
  - id: openwiki-source-c6ca9bf34f466f7e7e626c95
    resource: repo://server.js
  - id: openwiki-source-bb9877269e5d9da268e5bffd
    resource: repo://test/helpers_test.js
generated: { by: "claude-code", at: "2026-11-30T12:14:36.868Z" }
---


# Server composition and middleware pipeline

The front-end is a single Node.js/Express process (`server.js`, started with
`npm start`). It serves the static storefront from `public/` and exposes a JSON API
that proxies to backend microservices. Each API area is its own Express sub-app
(`api/basket`, `api/inventory`, `api/orders`, `api/user`, `api/metrics`) exported as
`module.exports = app` and mounted into the main app with `app.use(...)`.

## Request pipeline

Middleware runs in registration order:

1. **`helpers.rewriteSlash`** — any URL longer than `/` that ends in `/` is
   redirected (`301`) to the same URL without the trailing slash. If the stripped
   path still contains `//`, the request is rejected with `400 invalid URL to
   redirect to`, which blocks open-redirect style URLs such as
   `//evil.example/`.
2. **Metrics sub-app** — starts a timer for every request and serves
   `GET /metrics` (see [metrics](../operations/metrics.md)).
3. **`express.static("public")`** — serves HTML, JS, CSS and images. Because it is
   registered *before* the session middleware, static asset requests never create
   sessions.
4. **Session** — `express-session` with `config.session` (in-memory store) by default,
   or `config.session_redis` (a `connect-redis` store at host `session-db`) when the
   `SESSION_REDIS` environment variable is set. Both use cookie name `md.sid`, a
   hard-coded secret, `resave: false` and `saveUninitialized: true`, so every API
   request gets a session (and session id) immediately.
5. **`bodyParser.json()`** and **`cookieParser()`**.
6. **`helpers.sessionMiddleware`** — declared with four parameters
   `(err, req, res, next)`, so Express treats it as error-handling middleware and it
   does not run for normal requests.
7. **`morgan("dev")`** request logging.
8. **API sub-apps** in the order basket, inventory, orders, user.
9. **`helpers.errorHandler`** — final error middleware, responding
   `{message, error}` as JSON with `err.status || 500`.

The server listens on `process.env.PORT` or `8079`.

Note that a sub-app created with `express()` has its own settings, so the
`app.get("env")` value passed to `getCustomerId` comes from each sub-app's
`NODE_ENV`-derived environment.

## Shared helpers (`helpers/index.js`)

| Helper | Purpose |
| --- | --- |
| `respondSuccessBody(res, body)` | Write status 200 and the body. |
| `respondStatusBody(res, status, body)` | Write the given status and body (used to relay downstream statuses). |
| `respondStatus(res, status)` | Status only, empty body. |
| `simpleHttpRequest(url, res, next)` | `request.get` the URL and relay the body with 200; transport errors go to `next`. |
| `getCustomerId(req, env)` | Resolve the customer for a request — see [customer identity and sessions](../concepts/customer-identity-and-sessions.md). |
| `errorHandler`, `rewriteSlash`, `sessionMiddleware` | Middleware described above. |

The helpers write responses with `res.writeHeader`/`res.write`/`res.end`, so no
`Content-Type` is set; the browser pages parse JSON themselves or via `$.getJSON`.

## Error handling model

- Errors passed to `next(err)` reach `errorHandler`. Handlers rarely set
  `err.status`, so most failures surface as HTTP 500 with a JSON body.
- Errors thrown synchronously inside a route (for example the "User not logged in."
  check in `api/orders`) are also caught by Express and rendered by `errorHandler`.
- Errors thrown inside asynchronous `request` callbacks (typically `JSON.parse`
  of an unexpected downstream body) are not caught by Express.

## Configuration summary

| Setting | Source | Default |
| --- | --- | --- |
| Port | `PORT` env | `8079` |
| Session store | `SESSION_REDIS` env (any value) | in-memory |
| Environment (`development` enables custId override) | `NODE_ENV` | Express default `development`; the Docker image sets `production` |
| Backend domain suffix | `--domain=` CLI arg | none — see [backend service endpoints](./backend-service-endpoints.md) |

## Tests

`test/helpers_test.js` covers `rewriteSlash` (400 for `//category.html/`, 301 for
`/category.html/`), `errorHandler` status/body, the respond helpers and
`simpleHttpRequest` success/failure via `sinon` stubs of `request.get`.
