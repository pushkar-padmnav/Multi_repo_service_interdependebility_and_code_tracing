# Payload samples

Generated from the OpenWiki files only (no MCP, no source code). Inventory: `service-inventory/services.json`.

## user/user

Go (go-kit + gorilla/mux). Serves 14 non-ops endpoints. No outbound calls, no messaging. Ops endpoints (/health, /metrics) skipped.

### GET /login

**accepts** — status `none`

- No body. Credentials only via `Authorization: Basic` header (r.BasicAuth()); quickstart example: curl -u Eve_Berger:eve .../login. Missing/invalid header -> 401.

Evidence: openwiki/api/http-api.md#request-decoding (repo://api/transport.go#L117-L159); openwiki/quickstart.md (repo://README.md)

**returns** — status `partial`, `application/hal+json`, type `users.User (wrapped)`

```json
{
  "user": {
    "firstName": "Eve",
    "lastName": "Berger",
    "username": "Eve_Berger",
    "id": "57a98d98e4b00679b4a830af",
    "_links": {
      "customer": {
        "href": "http://user/customers/57a98d98e4b00679b4a830af"
      },
      "self": {
        "href": "http://user/customers/57a98d98e4b00679b4a830af"
      },
      "addresses": {
        "href": "http://user/customers/57a98d98e4b00679b4a830af/addresses"
      },
      "cards": {
        "href": "http://user/customers/57a98d98e4b00679b4a830af/cards"
      }
    }
  }
}
```

- Wiki says addresses/cards are loaded and card numbers masked (last 4 kept), but the data-model table marks Addresses/Cards as hidden in JSON, so they are not shown in the sample; see open questions.
- password, salt, email are never returned.
- Wrong password -> 401; unknown username -> 500 (not found).
- Errors (any status) use body {error, status_code, status_text}; 401 only for ErrUnauthorized, everything else 500 (incl. not found / invalid id).

Evidence: openwiki/api/http-api.md#response-shapes (repo://api/endpoints.go#L75-L111); openwiki/domain/accounts-and-data-model.md#entities (repo://users/users.go); openwiki/domain/accounts-and-data-model.md#passwords-and-login (repo://api/service.go)

### POST /register

**accepts** — status `complete`, `application/json`, type `register request`

```json
{
  "username": "Eve_Berger",
  "password": "eve",
  "email": "eve@example.com",
  "firstName": "Eve",
  "lastName": "Berger"
}
```

- No field is required: Validate() is never called on a request path, so empty fields are accepted.
- Duplicate username -> 500 (unique index on customers.username).
- Password is stored as hex(sha1(salt+password)); salt generated server-side.
- Malformed JSON -> 500.

Evidence: openwiki/api/http-api.md#route-table (repo://api/transport.go#L27-L100); openwiki/domain/accounts-and-data-model.md#passwords-and-login (repo://api/service.go); openwiki/persistence/database-and-mongodb.md#collections-and-document-shape (repo://db/mongodb/mongodb.go)

**returns** — status `complete`, `application/hal+json`

```json
{
  "id": "57a98d98e4b00679b4a830af"
}
```

- Errors (any status) use body {error, status_code, status_text}; 401 only for ErrUnauthorized, everything else 500 (incl. not found / invalid id).

Evidence: openwiki/api/http-api.md#response-shapes (repo://api/endpoints.go#L75-L111)

### GET /customers

**accepts** — status `none`

Evidence: openwiki/api/http-api.md#request-decoding (repo://api/transport.go#L117-L159)

**returns** — status `partial`, `application/hal+json`, type `[]users.User in _embedded`

```json
{
  "_embedded": {
    "customer": [
      {
        "firstName": "Eve",
        "lastName": "Berger",
        "username": "Eve_Berger",
        "id": "57a98d98e4b00679b4a830af",
        "_links": {
          "customer": {
            "href": "http://user/customers/57a98d98e4b00679b4a830af"
          },
          "self": {
            "href": "http://user/customers/57a98d98e4b00679b4a830af"
          },
          "addresses": {
            "href": "http://user/customers/57a98d98e4b00679b4a830af/addresses"
          },
          "cards": {
            "href": "http://user/customers/57a98d98e4b00679b4a830af/cards"
          }
        }
      }
    ]
  }
}
```

- Whole collection, no pagination.
- No page/size metadata (not Spring-style paging).

Evidence: openwiki/api/http-api.md#response-shapes (repo://api/endpoints.go#L75-L111); openwiki/domain/accounts-and-data-model.md#entities (repo://users/users.go); openwiki/persistence/database-and-mongodb.md#reads

### GET /customers/{id}

**accepts** — status `none`

Path params: `{"id": "57a98d98e4b00679b4a830af"}`

- id must be ObjectId hex, else 500 'Invalid Id Hex'.

Evidence: openwiki/api/http-api.md#request-decoding (repo://api/transport.go#L117-L159)

**returns** — status `partial`, `application/hal+json`, type `users.User`

```json
{
  "firstName": "Eve",
  "lastName": "Berger",
  "username": "Eve_Berger",
  "id": "57a98d98e4b00679b4a830af",
  "_links": {
    "customer": {
      "href": "http://user/customers/57a98d98e4b00679b4a830af"
    },
    "self": {
      "href": "http://user/customers/57a98d98e4b00679b4a830af"
    },
    "addresses": {
      "href": "http://user/customers/57a98d98e4b00679b4a830af/addresses"
    },
    "cards": {
      "href": "http://user/customers/57a98d98e4b00679b4a830af/cards"
    }
  }
}
```

- Bare object, no envelope.
- Missing id -> 500, not 404.
- Errors (any status) use body {error, status_code, status_text}; 401 only for ErrUnauthorized, everything else 500 (incl. not found / invalid id).

Evidence: openwiki/api/http-api.md#response-shapes (repo://api/endpoints.go#L75-L111); openwiki/domain/accounts-and-data-model.md#entities (repo://users/users.go); openwiki/domain/accounts-and-data-model.md#hateoas-links-usersgo (repo://users/links.go)

### GET /customers/{id}/addresses

**accepts** — status `none`

Path params: `{"id": "57a98d98e4b00679b4a830af"}`

Evidence: openwiki/api/http-api.md#request-decoding (repo://api/transport.go#L117-L159)

**returns** — status `partial`, `application/hal+json`, type `[]users.Address in _embedded`

```json
{
  "_embedded": {
    "address": [
      {
        "street": "Whitelees Road",
        "number": "246",
        "country": "United Kingdom",
        "city": "Glasgow",
        "postcode": "G67 3DL",
        "id": "57a98d98e4b00679b4a830b0",
        "_links": {
          "address": {
            "href": "http://user/addresses/57a98d98e4b00679b4a830b0"
          },
          "self": {
            "href": "http://user/addresses/57a98d98e4b00679b4a830b0"
          }
        }
      }
    ]
  }
}
```

- Field types are not stated by the wiki; string types for address/card fields are assumed.

Evidence: openwiki/api/http-api.md#response-shapes (repo://api/endpoints.go#L75-L111); openwiki/domain/accounts-and-data-model.md#entities (repo://users/users.go)

### GET /customers/{id}/cards

**accepts** — status `none`

Path params: `{"id": "57a98d98e4b00679b4a830af"}`

Evidence: openwiki/api/http-api.md#request-decoding (repo://api/transport.go#L117-L159)

**returns** — status `partial`, `application/hal+json`, type `[]users.Card in _embedded`

```json
{
  "_embedded": {
    "card": [
      {
        "longNum": "5544154011345918",
        "expires": "08/27",
        "ccv": "958",
        "id": "57a98d98e4b00679b4a830b1",
        "_links": {
          "card": {
            "href": "http://user/cards/57a98d98e4b00679b4a830b1"
          },
          "self": {
            "href": "http://user/cards/57a98d98e4b00679b4a830b1"
          }
        }
      }
    ]
  }
}
```

- Field types are not stated by the wiki; string types for address/card fields are assumed.
- Card longNum and ccv returned in clear (masking only on /login).

Evidence: openwiki/api/http-api.md#response-shapes (repo://api/endpoints.go#L75-L111); openwiki/domain/accounts-and-data-model.md#entities (repo://users/users.go)

### GET /cards

**accepts** — status `none`

Evidence: openwiki/api/http-api.md#request-decoding (repo://api/transport.go#L117-L159)

**returns** — status `partial`, `application/hal+json`

```json
{
  "_embedded": {
    "card": [
      {
        "longNum": "5544154011345918",
        "expires": "08/27",
        "ccv": "958",
        "id": "57a98d98e4b00679b4a830b1",
        "_links": {
          "card": {
            "href": "http://user/cards/57a98d98e4b00679b4a830b1"
          },
          "self": {
            "href": "http://user/cards/57a98d98e4b00679b4a830b1"
          }
        }
      }
    ]
  }
}
```

- Whole collection, no pagination.
- Field types are not stated by the wiki; string types for address/card fields are assumed.
- Card numbers/CCV in clear.

Evidence: openwiki/api/http-api.md#response-shapes (repo://api/endpoints.go#L75-L111); openwiki/domain/accounts-and-data-model.md#entities (repo://users/users.go)

### GET /cards/{id}

**accepts** — status `none`

Path params: `{"id": "57a98d98e4b00679b4a830b1"}`

- Non-hex id -> 500.

Evidence: openwiki/api/http-api.md#request-decoding (repo://api/transport.go#L117-L159)

**returns** — status `partial`, `application/hal+json`

```json
{
  "longNum": "5544154011345918",
  "expires": "08/27",
  "ccv": "958",
  "id": "57a98d98e4b00679b4a830b1",
  "_links": {
    "card": {
      "href": "http://user/cards/57a98d98e4b00679b4a830b1"
    },
    "self": {
      "href": "http://user/cards/57a98d98e4b00679b4a830b1"
    }
  }
}
```

- Bare object.
- Missing id -> 500.
- Field types are not stated by the wiki; string types for address/card fields are assumed.
- Errors (any status) use body {error, status_code, status_text}; 401 only for ErrUnauthorized, everything else 500 (incl. not found / invalid id).

Evidence: openwiki/api/http-api.md#response-shapes (repo://api/endpoints.go#L75-L111); openwiki/domain/accounts-and-data-model.md#entities (repo://users/users.go)

### GET /addresses

**accepts** — status `none`

Evidence: openwiki/api/http-api.md#request-decoding (repo://api/transport.go#L117-L159)

**returns** — status `partial`, `application/hal+json`

```json
{
  "_embedded": {
    "address": [
      {
        "street": "Whitelees Road",
        "number": "246",
        "country": "United Kingdom",
        "city": "Glasgow",
        "postcode": "G67 3DL",
        "id": "57a98d98e4b00679b4a830b0",
        "_links": {
          "address": {
            "href": "http://user/addresses/57a98d98e4b00679b4a830b0"
          },
          "self": {
            "href": "http://user/addresses/57a98d98e4b00679b4a830b0"
          }
        }
      }
    ]
  }
}
```

- Whole collection, no pagination.
- Field types are not stated by the wiki; string types for address/card fields are assumed.

Evidence: openwiki/api/http-api.md#response-shapes (repo://api/endpoints.go#L75-L111); openwiki/domain/accounts-and-data-model.md#entities (repo://users/users.go)

### GET /addresses/{id}

**accepts** — status `none`

Path params: `{"id": "57a98d98e4b00679b4a830b0"}`

- Non-hex id -> 500.

Evidence: openwiki/api/http-api.md#request-decoding (repo://api/transport.go#L117-L159)

**returns** — status `partial`, `application/hal+json`

```json
{
  "street": "Whitelees Road",
  "number": "246",
  "country": "United Kingdom",
  "city": "Glasgow",
  "postcode": "G67 3DL",
  "id": "57a98d98e4b00679b4a830b0",
  "_links": {
    "address": {
      "href": "http://user/addresses/57a98d98e4b00679b4a830b0"
    },
    "self": {
      "href": "http://user/addresses/57a98d98e4b00679b4a830b0"
    }
  }
}
```

- Bare object.
- Missing id -> 500.
- Field types are not stated by the wiki; string types for address/card fields are assumed.
- Errors (any status) use body {error, status_code, status_text}; 401 only for ErrUnauthorized, everything else 500 (incl. not found / invalid id).

Evidence: openwiki/api/http-api.md#response-shapes (repo://api/endpoints.go#L75-L111); openwiki/domain/accounts-and-data-model.md#entities (repo://users/users.go)

### POST /customers

**accepts** — status `partial`, `application/json`, type `users.User`

```json
{
  "firstName": "Eve",
  "lastName": "Berger",
  "username": "Eve_Berger",
  "password": "eve"
}
```

- Body decoded into users.User; wiki says it can include nested addresses/cards (created first by CreateUser), but their JSON keys are not given (Addresses/Cards are 'hidden' in JSON) so they are omitted.
- email is hidden in JSON, so it is probably not accepted here; unclear.
- Server adds id and salt; duplicate username -> 500.

Evidence: openwiki/api/http-api.md#route-table (repo://api/transport.go#L27-L100); openwiki/domain/accounts-and-data-model.md#passwords-and-login; openwiki/architecture/service-layering.md#service-apiservicego (repo://api/service.go); openwiki/persistence/database-and-mongodb.md#writes (repo://db/mongodb/mongodb.go)

**returns** — status `complete`, `application/hal+json`

```json
{
  "id": "57a98d98e4b00679b4a830af"
}
```

Evidence: openwiki/api/http-api.md#response-shapes (repo://api/endpoints.go#L75-L111)

### POST /addresses

**accepts** — status `complete`, `application/json`, type `address fields + userID`

```json
{
  "street": "Whitelees Road",
  "number": "246",
  "country": "United Kingdom",
  "city": "Glasgow",
  "postcode": "G67 3DL",
  "userID": "57a98d98e4b00679b4a830af"
}
```

- Empty/missing userID stores an unattached document.
- Non-hex userID -> 500; unknown customer leaves an orphaned document (still errors).
- Server adds id.
- Field types are not stated by the wiki; string types for address/card fields are assumed.
- Dredd hooks (apispec/hooks.js) inject bodies for this POST but the wiki does not reproduce them.

Evidence: openwiki/api/http-api.md#route-table (repo://api/transport.go#L27-L100); openwiki/api/http-api.md#request-decoding (repo://api/transport.go#L117-L159); openwiki/domain/accounts-and-data-model.md#entities (repo://users/users.go); openwiki/persistence/database-and-mongodb.md#writes (repo://db/mongodb/mongodb.go); openwiki/testing/test-strategy.md#integration-checks-make-dockertest (repo://apispec/hooks.js)

**returns** — status `complete`, `application/hal+json`

```json
{
  "id": "57a98d98e4b00679b4a830b0"
}
```

Evidence: openwiki/api/http-api.md#response-shapes (repo://api/endpoints.go#L75-L111)

### POST /cards

**accepts** — status `complete`, `application/json`, type `card fields + userID`

```json
{
  "longNum": "5544154011345918",
  "expires": "08/27",
  "ccv": "958",
  "userID": "57a98d98e4b00679b4a830af"
}
```

- Empty/missing userID stores an unattached document.
- Non-hex userID -> 500; unknown customer leaves an orphaned document (still errors).
- Server adds id.
- Field types are not stated by the wiki; string types for address/card fields are assumed.
- Dredd hooks (apispec/hooks.js) inject bodies for this POST but the wiki does not reproduce them.

Evidence: openwiki/api/http-api.md#route-table (repo://api/transport.go#L27-L100); openwiki/api/http-api.md#request-decoding (repo://api/transport.go#L117-L159); openwiki/domain/accounts-and-data-model.md#entities (repo://users/users.go); openwiki/persistence/database-and-mongodb.md#writes (repo://db/mongodb/mongodb.go); openwiki/testing/test-strategy.md#integration-checks-make-dockertest (repo://apispec/hooks.js)

**returns** — status `complete`, `application/hal+json`

```json
{
  "id": "57a98d98e4b00679b4a830b1"
}
```

Evidence: openwiki/api/http-api.md#response-shapes (repo://api/endpoints.go#L75-L111)

### DELETE /{entity}/{id}

**accepts** — status `none`

Path params: `{"entity": "customers", "id": "57a98d98e4b00679b4a830af"}`

- entity is used directly as MongoDB collection name (customers, addresses, cards; not whitelisted).
- Path must have exactly 2 segments, else 500.
- Deleting a customer cascades to its addresses and cards.

Evidence: openwiki/api/http-api.md#request-decoding (repo://api/transport.go#L117-L159); openwiki/persistence/database-and-mongodb.md#delete-cascade (repo://db/mongodb/mongodb.go)

**returns** — status `complete`, `application/hal+json`

```json
{
  "status": true
}
```

Evidence: openwiki/api/http-api.md#response-shapes (repo://api/endpoints.go#L75-L111)

## Open questions

- user: GET /login response wraps the user under key "user" and the type is written `users.User`; this looks like a name substitution in the wiki. Confirm the real wrapper key before matching against callers.
- user: the data-model table marks Addresses/Cards as hidden in JSON, yet /login is described as returning the user 'with addresses/cards loaded and card numbers masked'. Are addresses/cards present in the login JSON, and under which keys?
- user: POST /customers is said to hash the `password` field from the request body, but Password is marked hidden in JSON (which would also block decoding). Which fields does POST /customers really accept (password? email? nested addresses/cards)?
- user: JSON names for Address and Card fields (street, number, country, city, postcode, longNum, expires, ccv) are given without stating whether they are JSON or BSON tags, and their types are not stated.
- user: the userID key on POST /addresses and /cards is written `userID` on the API page and `userid` on the persistence page; exact key casing unconfirmed.
- user: the Dredd hooks inject sample bodies for /register, /addresses and /cards, and apispec/mock.json has a fixture customer/card/address, but the wiki does not reproduce them; those would confirm the field sets.
