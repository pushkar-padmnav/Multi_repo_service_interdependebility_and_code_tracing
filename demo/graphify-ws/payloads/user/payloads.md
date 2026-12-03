# Payload samples: user

Service `user/user` (Go, go-kit). Responses are `application/hal+json`. `/health` and `/metrics` skipped. No outbound calls or messaging.

## GET /login
Accepts: no body. HTTP Basic auth header (username:password); missing -> 401.
Returns (`userResponse`):
```json
{"user": {"firstName": "Eve", "lastName": "Berger", "username": "eve", "id": "57a98d98e4b00679b4a830af",
  "_links": {"customer": {"href": "http://user/customers/57a98d98e4b00679b4a830af"}, "self": {"href": "http://user/customers/57a98d98e4b00679b4a830af"}}}}
```

## POST /register
Accepts (`registerRequest`):
```json
{"username": "eve", "password": "s3cret", "email": "eve@example.com", "firstName": "Eve", "lastName": "Berger"}
```
Returns: `{"id": "57a98d98e4b00679b4a830af"}`

## GET /customers/{id}
Accepts: path `id`; optional `/addresses` or `/cards` suffix. Returns `users.User`:
```json
{"firstName": "Eve", "lastName": "Berger", "username": "eve", "id": "57a98d98e4b00679b4a830af", "_links": {"self": {"href": "http://user/customers/57a98d98e4b00679b4a830af"}}}
```
Email, password, salt are never returned. Without id: `{"_embedded": {"customer": [...]}}`.

## GET /cards/{id}
Returns `users.Card`:
```json
{"longNum": "************5918", "expires": "08/19", "ccv": "958", "id": "57a98d98e4b00679b4a830b1", "_links": {"self": {"href": "http://user/cards/57a98d98e4b00679b4a830b1"}}}
```
Without id: `{"_embedded": {"card": [...]}}`.

## GET /addresses/{id}
Returns `users.Address`:
```json
{"street": "Whitehall Road", "number": "246", "country": "United Kingdom", "city": "Gateshead", "postcode": "NE8 1XA", "id": "57a98d98e4b00679b4a830b0", "_links": {"self": {"href": "http://user/addresses/57a98d98e4b00679b4a830b0"}}}
```
Without id: `{"_embedded": {"address": [...]}}`.

## POST /customers
Accepts (`users.User`; password/email are `json:"-"`):
```json
{"firstName": "Eve", "lastName": "Berger", "username": "eve"}
```
Returns: `{"id": "57a98d98e4b00679b4a830af"}`

## POST /addresses
Accepts (`addressPostRequest`):
```json
{"street": "Whitehall Road", "number": "246", "country": "United Kingdom", "city": "Gateshead", "postcode": "NE8 1XA", "userID": "57a98d98e4b00679b4a830af"}
```
Returns: `{"id": "57a98d98e4b00679b4a830b0"}`

## POST /cards
Accepts (`cardPostRequest`):
```json
{"longNum": "5544154011345918", "expires": "08/19", "ccv": "958", "userID": "57a98d98e4b00679b4a830af"}
```
Returns: `{"id": "57a98d98e4b00679b4a830b1"}`

## DELETE /{entity}/{id}
Accepts: no body; path `entity` (e.g. `cards`), `id`. Returns (`statusResponse`): `{"status": true}`

## Open questions
- `users.Href` embeds an unexported string; `_links` values may serialize as `{}` rather than `{"href": ...}`.
- POST /customers cannot receive a password (`json:"-"`) yet `Validate()` requires one.
- Router uses PathPrefix for several routes, so path templates are approximations.
