# front-end payload samples

Source of truth: `payloads.json` (56 items: 26 serves, 30 calls). The front-end is an Express gateway: most responses are proxied unchanged from other services, so only fields visible in front-end code are shown. Status `none` = no body; `unknown` = body proxied, fields defined in another repo.

IDs below are dummy values. Customer id `57a98d98e4b00679b4a830af`, item id `03fef6ac-1896-4ce8-bd69-b798f85c6e0b`.

## Serves (browser -> front-end)

### GET /cart
- accepts: none (`custId` query param only in development env)
- returns: `unknown` - carts `GET /carts/{custId}/items` body, proxied (api/cart/index.js#L20)

### DELETE /cart
- accepts: none; returns: none (status of carts DELETE only) (api/cart/index.js#L25)

### DELETE /cart/{id}
- accepts: path param `id`; returns: none (api/cart/index.js#L42)

### POST /cart
accepts (`complete`, api/cart/index.js#L65; `id` required):
```json
{"id": "03fef6ac-1896-4ce8-bd69-b798f85c6e0b"}
```
returns: none (HTTP 201 only)

### POST /cart/update
accepts (`complete`, api/cart/index.js#L110; both required):
```json
{"id": "03fef6ac-1896-4ce8-bd69-b798f85c6e0b", "quantity": 3}
```
returns: none (HTTP 202 only)

### GET /catalogue/images*
- accepts: none (URL appended to catalogue); returns: `image/*` binary stream (api/catalogue/index.js#L10)

### GET /catalogue*
- accepts: none (path/query forwarded); returns: `unknown`, catalogue body proxied (api/catalogue/index.js#L17)

### GET /tags
- accepts: none; returns: `unknown`, catalogue `/tags` body proxied (api/catalogue/index.js#L21)

### GET /orders
- accepts: none (requires `logged_in` cookie)
- returns (`partial`, HTTP 201, api/orders/index.js#L39): array of `_embedded.customerOrders`; element fields not in this repo
```json
[]
```

### GET /orders/*
- accepts: none; returns: `unknown`, orders body piped (api/orders/index.js#L43)

### POST /orders
- accepts: none (body only logged; requires `logged_in` cookie)
- returns: `unknown`, orders POST response, status copied (api/orders/index.js#L48)

### GET /customers/{id}
- accepts: none (path id ignored, session customer used)
- returns (`partial`, api/orders/index.js#L67):
```json
{"_links": {"customer": {"href": "http://user/customers/57a98d98e4b00679b4a830af"}, "addresses": {"href": "http://user/customers/57a98d98e4b00679b4a830af/addresses"}, "cards": {"href": "http://user/customers/57a98d98e4b00679b4a830af/cards"}}}
```

### GET /cards/{id}, GET /customers, GET /addresses, GET /cards
- accepts: none; returns: `unknown`, user service body proxied (api/user/index.js#L10-L21)

### POST /customers
- accepts: `type-only`, req.body forwarded unchanged (api/user/index.js#L25); returns: `unknown`, HTTP 200

### POST /addresses
accepts (`partial`, api/user/index.js#L45; `userID` is set by front-end, other fields forwarded unchanged):
```json
{"userID": "57a98d98e4b00679b4a830af"}
```
returns: `unknown`, HTTP 200

### GET /card
returns (`complete`, api/user/index.js#L77; `{"status_code": 500}` if none):
```json
{"number": "5918"}
```

### GET /address
returns (`partial`, api/user/index.js#L100): first `_embedded.address` element of the user service, unchanged; `{"status_code": 500}` if none.

### POST /cards
accepts (`partial`, api/user/index.js#L109):
```json
{"userID": "57a98d98e4b00679b4a830af"}
```
returns: `unknown`, HTTP 200

### DELETE /customers/{id}, /addresses/{id}, /cards/{id}
- accepts: path param `id`; returns: `unknown`, stringified user service response (api/user/index.js#L130, L147, L164)

### POST /register
- accepts: `type-only`, body forwarded unchanged (api/user/index.js#L180)
- returns (`complete`, api/user/index.js#L242; sets `logged_in` cookie):
```json
{"id": "57a98d98e4b00679b4a830af"}
```

### GET /login
- accepts: none; header `Authorization: Basic ...` forwarded (api/user/index.js#L250)
- returns (`complete`, `text/html`): `Cookie is set` (sets `logged_in` cookie; 401 on failure)

## Calls (front-end -> other services)

### Carts
| Call | sends | expects |
|---|---|---|
| GET http://carts/carts/{custId}/items | none | `unknown` (relayed) |
| DELETE http://carts/carts/{custId} | none | none (status only) |
| DELETE http://carts/carts/{custId}/items/{id} | none | none (status only) |
| POST http://carts/carts/{custId}/items | see below | none (201) |
| PATCH http://carts/carts/{custId}/items | see below | none (202) |
| GET http://carts/carts/{custId}/merge | query `sessionId=qEzLqnTX7-fMbN3pvEF2E8jLm1L6bOt1` | ignored |

POST sends (api/cart/index.js#L87):
```json
{"itemId": "03fef6ac-1896-4ce8-bd69-b798f85c6e0b", "unitPrice": 14.99}
```
PATCH sends (api/cart/index.js#L135):
```json
{"itemId": "03fef6ac-1896-4ce8-bd69-b798f85c6e0b", "quantity": 3, "unitPrice": 14.99}
```

### Catalogue
- GET http://catalogue/catalogue/{id}: expects (`partial`, api/cart/index.js#L87) `{"id": "03fef6ac-1896-4ce8-bd69-b798f85c6e0b", "price": 14.99}` (only these two fields read)
- GET http://catalogue/catalogue/images*, GET http://catalogue/catalogue*, GET http://catalogue/tags: sends none; expects `unknown` (relayed)

### Orders
- GET http://orders/orders/search/customerId: query `sort=date&custId=57a98d98e4b00679b4a830af`; expects (`partial`, api/orders/index.js#L31) `{"_embedded": {"customerOrders": []}}`; 404 = empty
- GET http://orders/orders/*: sends none; expects `unknown` (piped)
- POST http://orders/orders sends (`complete`, api/orders/index.js#L70); expects `unknown`:
```json
{"customer": "http://user/customers/57a98d98e4b00679b4a830af", "address": "http://user/addresses/57a98d98e4b00679b4a830b2", "card": "http://user/cards/57a98d98e4b00679b4a830b0", "items": "http://carts/carts/57a98d98e4b00679b4a830af/items"}
```
- GET runtime URL `_links.addresses.href` (e.g. http://user/customers/57a98d98e4b00679b4a830af/addresses), api/orders/index.js#L83: expects `{"_embedded": {"address": [{"_links": {"self": {"href": "http://user/addresses/57a98d98e4b00679b4a830b2"}}}]}}`
- GET runtime URL `_links.cards.href` (e.g. http://user/customers/57a98d98e4b00679b4a830af/cards), api/orders/index.js#L98: expects `{"_embedded": {"card": [{"_links": {"self": {"href": "http://user/cards/57a98d98e4b00679b4a830b0"}}}]}}`

### User
| Call | sends | expects |
|---|---|---|
| GET http://user/customers | none | `unknown` |
| GET http://user/customers/{custId} | none | `_links.customer/addresses/cards.href` (partial, api/orders/index.js#L67) |
| GET http://user/cards/{id} | none | `unknown` |
| GET http://user/addresses | none | `unknown` |
| GET http://user/cards | none | `unknown` |
| POST http://user/customers | `type-only` (body forwarded) | `unknown` |
| POST http://user/addresses | `{"userID": "57a98d98e4b00679b4a830af"}` + forwarded fields | `unknown` |
| POST http://user/cards | `{"userID": "57a98d98e4b00679b4a830af"}` + forwarded fields | `unknown` |
| GET http://user/customers/{custId}/cards | none | `{"_embedded": {"card": [{"longNum": "5544154011345918"}]}}` (partial) |
| GET http://user/customers/{custId}/addresses | none | `_embedded.address` array, first element relayed (partial) |
| DELETE http://user/customers/{id} | none | `unknown` |
| DELETE http://user/addresses/{id} | none | `unknown` |
| DELETE http://user/cards/{id} | none | `unknown` |
| POST http://user/register | `type-only` (body forwarded) | `{"id": "57a98d98e4b00679b4a830af"}`; `error` field means failure (partial) |
| GET http://user/login | header `Authorization: Basic ...` | `{"user": {"id": "57a98d98e4b00679b4a830af"}}` (partial) |

## Open questions

- Most proxied endpoints (cart, catalogue, orders, user) return bodies defined in other repos; their fields are left unknown here and should be filled from those services' payloads.
- POST /customers, /register, /addresses and /cards forward req.body unchanged; the field names a client must send are not visible in front-end code.
- GET /orders replies with HTTP 201, which looks unintentional.
