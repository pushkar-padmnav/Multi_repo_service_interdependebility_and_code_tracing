# Sample payloads — front-end

Built from the OpenWiki files in `openwiki/` only: no MCP server and no source code. Covers every item in `service-inventory/services.json`: 1 service (`front-end/front-end`), 28 served endpoints (`GET /metrics` skipped as an ops endpoint), 27 outbound calls and no messaging.

Field sources: **example** = the wiki shows the value · **model** = the wiki lists the field · **traced** = followed through the flow the wiki describes · **inferred** = implied by prose only.

Full per-field detail and evidence: `payloads.json`. Tracing notes: `_notes/front-end.md`.

## Status counts

| Payload | complete | partial | type-only | none | unknown |
|---|---|---|---|---|---|
| serves → accepts | 3 | 2 | 0 | 21 | 2 |
| serves → returns | 3 | 5 | 0 | 4 | 16 |
| calls → sends | 4 | 2 | 0 | 20 | 1 |
| calls → expects | 1 | 6 | 3 | 5 | 12 |

Rules that apply everywhere (from `architecture/overview.md`):
- The browser sends JSON bodies (`application/json; charset=utf-8`). The server installs only `bodyParser.json()`.
- Most failures return `{message, error}` from `helpers.errorHandler`, with HTTP 500 unless `err.status` is set.
- Proxy routes that use `helpers.simpleHttpRequest` always answer **200** with the raw upstream body. The upstream status is not forwarded.

---

## front-end/front-end — endpoints served

### Endpoints with a known body

#### POST `/cart` — accepts (complete)
```json
{ "id": "item-42" }
```
- `id` (model, required): if it is missing the route responds 500, not 400. The browser never sends a price.
- returns: 201 with no documented body.

#### POST `/cart/update` — accepts (complete)
```json
{ "id": "item-42", "quantity": 3 }
```
- `id`, `quantity` (model, required). The server applies `parseInt` to `quantity`.
- returns: 202 with no documented body.

#### GET `/login` — returns (complete, text/plain)
```json
"Cookie is set"
```
- The request has no body. It carries `Authorization: Basic base64(username:password)`.
- Sets the cookie `logged_in=<session id>` (1 h). Responds 401 on failure.

#### POST `/register` — accepts (partial) / returns (complete)
```json
{ "username": "eve", "password": "s3cret", "email": "eve@example.com" }
```
```json
{ "id": "cust-0001" }
```
- The browser also sends first and last name, but their JSON keys are not in the wiki. The body is forwarded unchanged to user.
- Any failure returns 500 with an empty body.

#### GET `/customers/{id}` — returns (partial)
```json
{ "_links": {
    "customer":  { "href": "http://user/customers/cust-0001" },
    "addresses": { "href": "http://user/customers/cust-0001/addresses" },
    "cards":     { "href": "http://user/customers/cust-0001/cards" } } }
```
- The path `{id}` is ignored and the session customerId is used instead. The body is the user customer, passed through. Only the HAL links are named in the wiki.

#### POST `/addresses` — accepts (partial)
```json
{ "userID": "cust-0001" }
```
- The server overwrites `userID` with `getCustomerId()`. The address fields themselves are not documented.

#### POST `/cards` — accepts (complete)
```json
{ "longNum": "4111111111111111", "expires": "08/29", "ccv": "123", "userID": "cust-0001" }
```
- `longNum`, `expires` and `ccv` come from the client.js table (model). The server injects `userID` (traced).

#### GET `/card` — returns (complete)
```json
{ "number": "1111" }
```
- Returns the last 4 digits of the first card. When there is no card it returns `{"status_code": 500}` with HTTP 200.

#### GET `/address` — returns (partial)
```json
{ "status_code": 500 }
```
- This body is only the no-address case (HTTP 200). Otherwise it returns the first address object, whose fields are not documented.

#### GET `/cart` — returns (partial)
```json
[ { "itemId": "item-42" } ]
```
- `itemId` is **inferred**: the navbar calls `/catalogue/<itemId>` for each item. The upstream carts status and body are forwarded.

#### GET `/orders` — returns (partial, HTTP 201)
```json
[]
```
- The array is the upstream `_embedded.customerOrders`; order fields are not documented. An upstream 404 gives `[]`. The route needs the `logged_in` cookie.

#### POST `/orders` — accepts (unknown) / returns (partial)
```json
{ "message": "Payment declined" }
```
- The wiki describes no browser body; the server builds the order from session data.
- orders's status and body are forwarded. The browser treats 201 as success and shows `message` on a 406.

### Endpoints without a request body (GET/DELETE) or with no documented body

| Method | Path | Path / query params | Returns |
|---|---|---|---|
| GET | `/catalogue/images/{path}` | `path` | unknown (image stream) |
| GET | `/catalogue` | `page`, `size`, `tags`, `sort` | unknown (catalogue body passed through, HTTP 200) |
| GET | `/catalogue/size` | `tags` | unknown (passed through) |
| GET | `/catalogue/{id}` | `id` | unknown (product; the price field is not named) |
| GET | `/tags` | — | unknown (passed through) |
| GET | `/cart` | `custId` (development only) | see above |
| DELETE | `/cart` | — | none (upstream status) |
| DELETE | `/cart/{id}` | `id` | none (upstream status) |
| GET | `/customers` | — | unknown |
| POST | `/customers` | — (body unknown, testing only) | unknown |
| DELETE | `/customers/{id}` | `id` | unknown |
| GET | `/addresses` | — | unknown |
| DELETE | `/addresses/{id}` | `id` | unknown |
| GET | `/cards` | — | unknown |
| GET | `/cards/{id}` | `id` | unknown |
| DELETE | `/cards/{id}` | `id` | unknown |
| GET | `/orders/{path}` | `path` | unknown (piped) |

---

## front-end/front-end — outbound calls

#### POST `/carts/{custId}/items` → `http://carts/carts` — sends (complete)
```json
{ "itemId": "item-42", "unitPrice": 12.99 }
```
- `itemId` comes from the browser's `id`. `unitPrice` is the price of the item fetched from catalogue just before. Both are traced.
- expects: only status **201**; the body is not read.

#### PATCH `/carts/{custId}/items` → `http://carts/carts` — sends (complete)
```json
{ "itemId": "item-42", "quantity": 3, "unitPrice": 12.99 }
```
- expects: only status **202**; the body is not read.

#### GET `/carts/{custId}/items` → `http://carts/carts` — expects (partial)
```json
[ { "itemId": "item-42" } ]
```
- `itemId` is inferred. front-end does not parse the body; it forwards it to the browser.

#### POST `/orders` → `http://orders` — sends (complete)
```json
{
  "customer": "http://user/customers/cust-0001",
  "address":  "http://user/addresses/addr-1",
  "card":     "http://user/cards/card-1",
  "items":    "http://carts/carts/cust-0001/items"
}
```
- Every value is a URL, not an embedded object. `customer` is `_links.customer.href`. `address` and `card` are the `self` hrefs of the first address and first card, or `null` if there is none. `items` is the cart items URL.
- expects (partial): status and body are forwarded. `message` is read by the browser on a 406.

#### GET `/orders/search/customerId?sort=date&custId={id}` → `http://orders` — expects (partial)
```json
{ "_embedded": { "customerOrders": [] } }
```
- A 404 is treated as no orders.

#### GET `/login` → `http://user` — expects (partial)
```json
{ "user": { "id": "cust-0001" } }
```
- The wiki says "`user.id` from the response". It is unclear whether `user` is a JSON key or a variable name. If it is a variable name, the field is a top-level `id` (see open question 1).
- sends: no body; the browser's `Authorization: Basic` header is forwarded.

#### POST `/register` → `http://user` — sends (partial) / expects (complete)
```json
{ "username": "eve", "password": "s3cret", "email": "eve@example.com" }
```
```json
{ "id": "cust-0001" }
```
- `id` becomes the session customerId. If an `error` field is present, registration fails.

#### GET `/customers/{custId}` → `http://user` — expects (partial)
```json
{ "_links": {
    "customer":  { "href": "http://user/customers/cust-0001" },
    "addresses": { "href": "http://user/customers/cust-0001/addresses" },
    "cards":     { "href": "http://user/customers/cust-0001/cards" } } }
```

#### GET (runtime href) → `runtime` — expects (partial)
```json
[ { "_links": { "self": { "href": "http://user/addresses/addr-1" } } } ]
```
- Follows `_links.addresses.href` and `_links.cards.href` and takes the first item's `self` href. The wiki does not say how the collection is wrapped, so it is shown as a plain array.

#### POST `/addresses` → `http://user` — sends (partial)
```json
{ "userID": "cust-0001" }
```
- The browser's address fields are also sent, but they are not documented.

#### POST `/cards` → `http://user` — sends (complete)
```json
{ "longNum": "4111111111111111", "expires": "08/29", "ccv": "123", "userID": "cust-0001" }
```

### Calls without a request body or with no documented body

| Method | Path | Target | Sends | Expects |
|---|---|---|---|---|
| GET | `/catalogue{rest}` | `http://catalogue` | query: page, size, tags, sort | unknown (not parsed) |
| GET | `/catalogue/images/{path}` | `http://catalogue` | none | unknown (streamed) |
| GET | `/tags` | `http://catalogue/tags` | none | unknown (not parsed) |
| GET | `/catalogue/{id}` | `http://catalogue` | path: id | **type-only**: parsed as JSON and its price read, but the price field is not named |
| DELETE | `/carts/{custId}` | `http://carts/carts` | path: custId | none (status only) |
| DELETE | `/carts/{custId}/items/{id}` | `http://carts/carts` | path: custId, id | none (status only) |
| GET | `/carts/{customerId}/merge?sessionId={sessionId}` | `http://carts/carts` | path: customerId; query: sessionId | none (not read) |
| GET | `/orders/{path}` | `http://orders` | none | unknown (piped) |
| GET | `/customers` | `http://user` | none | unknown |
| GET | `/customers/{custId}/cards` | `http://user` | path: custId | **type-only**: the first card's number is read, but the field name is not given |
| GET | `/customers/{custId}/addresses` | `http://user` | path: custId | **type-only**: the first address is read |
| GET | `/addresses` | `http://user` | none | unknown |
| GET | `/cards` | `http://user` | none | unknown |
| GET | `/cards/{id}` | `http://user` | path: id | unknown |
| POST | `/customers` | `http://user` | unknown (testing only) | unknown |
| DELETE | `/{customers\|addresses\|cards}/{id}` | `http://user` | path: id | unknown |

## Messaging

services.json lists no queues or topics, so there are no message payloads.

## Open questions

1. front-end GET /login: the wiki says `user.id` is read from the user /login response. Is `user` a JSON key (body `{"user": {"id": ...}}`), or the variable holding the parsed body (so the field is a top-level `id`)?
2. front-end → catalogue GET /catalogue/{id}: which response field holds the price that becomes `unitPrice`? The wiki names no product fields (name, image URL, tags, price).
3. front-end POST /register: what are the JSON keys for the first and last name that client.js `register()` sends?
4. front-end POST /addresses: which address fields does client.js `address()` send? Only the injected `userID` is documented.
5. front-end GET /card: which field of the user card holds the full number that is trimmed to 4 digits? `longNum`, as sent on create, is plausible but not stated. What wraps the card and address collections returned by `customers/{id}/cards` and `/addresses`?
6. front-end GET /cart and carts GET items: item fields are not documented. `itemId` is only implied by the navbar's per-item `/catalogue/<itemId>` lookup.
7. front-end → orders: what fields does an order in `_embedded.customerOrders` have, and what body comes back with a 201 from POST /orders?
8. front-end POST /orders: does the browser send any body? The wiki only says the server builds the order from session data.
9. front-end POST /customers (testing only): the body is not documented.
10. front-end GET /catalogue/size and GET /tags: the response shapes are not documented.
