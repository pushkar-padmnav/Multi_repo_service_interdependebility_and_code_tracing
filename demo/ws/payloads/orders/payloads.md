# Sample payloads — orders

Generated from `openwiki/` files only (no MCP server, no source code). Field sources: example / model / traced / inferred. See `payloads.json` for per-field detail.

## orders/orders

### serves: POST /orders

**accepts** — status `complete`, type `NewOrderResource`, `application/json`

```json
{
  "customer": "http://user/customers/57a98d98e4b00679b4a830af",
  "address": "http://user/addresses/57a98d98e4b00679b4a830ad",
  "card": "http://user/cards/57a98d98e4b00679b4a830ae",
  "items": "http://cart/carts/579f21ae98684924944651bf/items"
}
```
- Missing any field -> InvalidOrderException -> 406.
- @URL constraints on NewOrderResource are NOT enforced (no @Valid); only a null check.
- evidence: openwiki/workflows/order-creation.md#request; openwiki/workflows/order-creation.md#steps

**returns** — status `partial`, type `CustomerOrder`, `application/json`

```json
{
  "customerId": "57a98d98e4b00679b4a830af",
  "customer": {
    "_links": {
      "self": {
        "href": "http://user/customers/57a98d98e4b00679b4a830af"
      }
    }
  },
  "address": {
    "_links": {
      "self": {
        "href": "http://user/addresses/57a98d98e4b00679b4a830ad"
      }
    }
  },
  "card": {
    "_links": {
      "self": {
        "href": "http://user/cards/57a98d98e4b00679b4a830ae"
      }
    }
  },
  "items": [
    {
      "quantity": 10,
      "unitPrice": 1.99
    }
  ],
  "shipment": {
    "id": "3f0c2b1e-7a4d-4e8b-9a61-2c5d8f0e1b7a",
    "name": "57a98d98e4b00679b4a830af"
  },
  "date": "2026-12-01T12:00:00.000+0000",
  "total": 24.89
}
```
- HTTP 201 Created with the saved document. Swagger names the schema 'Order'.
- 406 on missing field or declined/unparseable payment; 500 on timeout/IO error.
- Mongo-generated @Id exists but the wiki does not give the JSON field name; omitted.
- customer/address/card are embedded snapshots; only _links.self is known (from the test mocks), other inner fields unknown.
- CustomerOrder has @JsonIgnoreProperties(ignoreUnknown = true): tolerant of extra fields.
- evidence: openwiki/workflows/order-creation.md#steps; openwiki/architecture/persistence-and-rest-api.md#the-customerorder-document

### serves: GET /orders

**accepts** — status `none`
- Spring Data REST paging/sort query parameters are not described in the wiki.
- evidence: openwiki/architecture/persistence-and-rest-api.md#endpoints

**returns** — status `partial`, type `OrdersList`, `application/hal+json`

```json
{
  "_embedded": {
    "<rel>": [
      {
        "customerId": "57a98d98e4b00679b4a830af",
        "customer": {
          "_links": {
            "self": {
              "href": "http://user/customers/57a98d98e4b00679b4a830af"
            }
          }
        },
        "address": {
          "_links": {
            "self": {
              "href": "http://user/addresses/57a98d98e4b00679b4a830ad"
            }
          }
        },
        "card": {
          "_links": {
            "self": {
              "href": "http://user/cards/57a98d98e4b00679b4a830ae"
            }
          }
        },
        "items": [
          {
            "quantity": 10,
            "unitPrice": 1.99
          }
        ],
        "shipment": {
          "id": "3f0c2b1e-7a4d-4e8b-9a61-2c5d8f0e1b7a",
          "name": "57a98d98e4b00679b4a830af"
        },
        "date": "2026-12-01T12:00:00.000+0000",
        "total": 24.89
      }
    ]
  }
}
```
- Swagger documents 200 with an OrdersList (fields not given in wiki).
- Mongo-generated @Id exists but the wiki does not give the JSON field name; omitted.
- customer/address/card are embedded snapshots; only _links.self is known (from the test mocks), other inner fields unknown.
- CustomerOrder has @JsonIgnoreProperties(ignoreUnknown = true): tolerant of extra fields.
- evidence: openwiki/architecture/persistence-and-rest-api.md#endpoints; openwiki/architecture/persistence-and-rest-api.md#openapi-contract

### serves: GET /orders/{id}

**accepts** — status `none`
- path params: `{"id": "5a1b2c3d4e5f60718293a4b5"}`
- id is the Mongo-generated document id.
- evidence: openwiki/architecture/persistence-and-rest-api.md#endpoints

**returns** — status `partial`, type `CustomerOrder`, `application/hal+json`

```json
{
  "customerId": "57a98d98e4b00679b4a830af",
  "customer": {
    "_links": {
      "self": {
        "href": "http://user/customers/57a98d98e4b00679b4a830af"
      }
    }
  },
  "address": {
    "_links": {
      "self": {
        "href": "http://user/addresses/57a98d98e4b00679b4a830ad"
      }
    }
  },
  "card": {
    "_links": {
      "self": {
        "href": "http://user/cards/57a98d98e4b00679b4a830ae"
      }
    }
  },
  "items": [
    {
      "quantity": 10,
      "unitPrice": 1.99
    }
  ],
  "shipment": {
    "id": "3f0c2b1e-7a4d-4e8b-9a61-2c5d8f0e1b7a",
    "name": "57a98d98e4b00679b4a830af"
  },
  "date": "2026-12-01T12:00:00.000+0000",
  "total": 24.89,
  "_links": {
    "self": {
      "href": "http://orders/orders/5a1b2c3d4e5f60718293a4b5"
    }
  }
}
```
- Item relation name is 'order'.
- Mongo-generated @Id exists but the wiki does not give the JSON field name; omitted.
- customer/address/card are embedded snapshots; only _links.self is known (from the test mocks), other inner fields unknown.
- CustomerOrder has @JsonIgnoreProperties(ignoreUnknown = true): tolerant of extra fields.
- evidence: openwiki/architecture/persistence-and-rest-api.md#endpoints; openwiki/architecture/persistence-and-rest-api.md#the-customerorder-document

### serves: GET /orders/search/customerId

**accepts** — status `none`
- query params: `{"custId": "57a98d98e4b00679b4a830af"}`
- CustomerOrderRepository.findByCustomerId exported at custom path 'customerId' with query param 'custId'.
- evidence: openwiki/architecture/persistence-and-rest-api.md#endpoints

**returns** — status `partial`, type `CustomerOrder (HAL collection)`, `application/hal+json`

```json
{
  "_embedded": {
    "<rel>": [
      {
        "customerId": "57a98d98e4b00679b4a830af",
        "customer": {
          "_links": {
            "self": {
              "href": "http://user/customers/57a98d98e4b00679b4a830af"
            }
          }
        },
        "address": {
          "_links": {
            "self": {
              "href": "http://user/addresses/57a98d98e4b00679b4a830ad"
            }
          }
        },
        "card": {
          "_links": {
            "self": {
              "href": "http://user/cards/57a98d98e4b00679b4a830ae"
            }
          }
        },
        "items": [
          {
            "quantity": 10,
            "unitPrice": 1.99
          }
        ],
        "shipment": {
          "id": "3f0c2b1e-7a4d-4e8b-9a61-2c5d8f0e1b7a",
          "name": "57a98d98e4b00679b4a830af"
        },
        "date": "2026-12-01T12:00:00.000+0000",
        "total": 24.89
      }
    ]
  }
}
```
- Mongo-generated @Id exists but the wiki does not give the JSON field name; omitted.
- customer/address/card are embedded snapshots; only _links.self is known (from the test mocks), other inner fields unknown.
- CustomerOrder has @JsonIgnoreProperties(ignoreUnknown = true): tolerant of extra fields.
- evidence: openwiki/architecture/persistence-and-rest-api.md#endpoints

### serves: PUT /orders/{id}

**accepts** — status `partial`, type `CustomerOrder`, `application/json`
- path params: `{"id": "5a1b2c3d4e5f60718293a4b5"}`

```json
{
  "customerId": "57a98d98e4b00679b4a830af",
  "customer": {
    "_links": {
      "self": {
        "href": "http://user/customers/57a98d98e4b00679b4a830af"
      }
    }
  },
  "address": {
    "_links": {
      "self": {
        "href": "http://user/addresses/57a98d98e4b00679b4a830ad"
      }
    }
  },
  "card": {
    "_links": {
      "self": {
        "href": "http://user/cards/57a98d98e4b00679b4a830ae"
      }
    }
  },
  "items": [
    {
      "quantity": 10,
      "unitPrice": 1.99
    }
  ],
  "shipment": {
    "id": "3f0c2b1e-7a4d-4e8b-9a61-2c5d8f0e1b7a",
    "name": "57a98d98e4b00679b4a830af"
  },
  "date": "2026-12-01T12:00:00.000+0000",
  "total": 24.89
}
```
- Wiki-only: framework default write verb of the exported MongoRepository; body assumed to be the CustomerOrder resource.
- evidence: openwiki/architecture/persistence-and-rest-api.md#endpoints

**returns** — status `unknown`
- Response not described in the wiki.
- evidence: openwiki/architecture/persistence-and-rest-api.md#endpoints

### serves: PATCH /orders/{id}

**accepts** — status `partial`, type `CustomerOrder`, `application/json`
- path params: `{"id": "5a1b2c3d4e5f60718293a4b5"}`

```json
{
  "customerId": "57a98d98e4b00679b4a830af",
  "customer": {
    "_links": {
      "self": {
        "href": "http://user/customers/57a98d98e4b00679b4a830af"
      }
    }
  },
  "address": {
    "_links": {
      "self": {
        "href": "http://user/addresses/57a98d98e4b00679b4a830ad"
      }
    }
  },
  "card": {
    "_links": {
      "self": {
        "href": "http://user/cards/57a98d98e4b00679b4a830ae"
      }
    }
  },
  "items": [
    {
      "quantity": 10,
      "unitPrice": 1.99
    }
  ],
  "shipment": {
    "id": "3f0c2b1e-7a4d-4e8b-9a61-2c5d8f0e1b7a",
    "name": "57a98d98e4b00679b4a830af"
  },
  "date": "2026-12-01T12:00:00.000+0000",
  "total": 24.89
}
```
- Wiki-only: framework default write verb of the exported MongoRepository; body assumed to be the CustomerOrder resource. PATCH may carry only a subset of fields.
- evidence: openwiki/architecture/persistence-and-rest-api.md#endpoints

**returns** — status `unknown`
- Response not described in the wiki.
- evidence: openwiki/architecture/persistence-and-rest-api.md#endpoints

### serves: DELETE /orders/{id}

**accepts** — status `none`
- path params: `{"id": "5a1b2c3d4e5f60718293a4b5"}`
- evidence: openwiki/architecture/persistence-and-rest-api.md#endpoints

**returns** — status `unknown`
- Response not described in the wiki.
- evidence: openwiki/architecture/persistence-and-rest-api.md#endpoints

### calls: POST /paymentAuth
Target: `http://payment[.domain]/paymentAuth`

**sends** — status `partial`, type `values.PaymentRequest`, `application/json`

```json
{
  "address": {
    "_links": {
      "self": {
        "href": "http://user/addresses/57a98d98e4b00679b4a830ad"
      }
    }
  },
  "card": {
    "_links": {
      "self": {
        "href": "http://user/cards/57a98d98e4b00679b4a830ae"
      }
    }
  },
  "customer": {
    "_links": {
      "self": {
        "href": "http://user/customers/57a98d98e4b00679b4a830af"
      }
    }
  },
  "amount": 24.89
}
```
- Field names from PaymentRequest{address, card, customer, amount}; whether the fetched objects carry _links when re-serialized is not stated.
- A duplicate resources.PaymentRequest exists but is unused.
- evidence: openwiki/workflows/order-creation.md#steps; openwiki/operations/configuration-and-observability.md#runtime-properties

**expects** — status `partial`, type `values.PaymentResponse`, `application/json`

```json
{
  "authorised": true
}
```
- A decline message is read from the response, but its JSON field name is not given in the wiki.
- Test mock returns {"authorised": true}.
- evidence: openwiki/workflows/order-creation.md#steps; openwiki/testing/test-strategy.md#mocks-testjson-serverserverpy

### calls: POST /shipping
Target: `http://shipping[.domain]/shipping`

**sends** — status `partial`, type `Shipment`, `application/json`

```json
{
  "id": "3f0c2b1e-7a4d-4e8b-9a61-2c5d8f0e1b7a",
  "name": "57a98d98e4b00679b4a830af"
}
```
- Shipment may have other fields; the wiki names only id and name.
- evidence: openwiki/workflows/order-creation.md#steps; openwiki/workflows/order-creation.md#steps

**expects** — status `partial`, type `Shipment`, `application/json`

```json
{
  "id": "3f0c2b1e-7a4d-4e8b-9a61-2c5d8f0e1b7a",
  "name": "57a98d98e4b00679b4a830af"
}
```
- Whole response body is stored as CustomerOrder.shipment; no field is checked.
- Test mock echoes the request body, so id/name are traced from the request.
- evidence: openwiki/architecture/persistence-and-rest-api.md#the-customerorder-document; openwiki/testing/test-strategy.md#mocks-testjson-serverserverpy

### calls: GET http://user/customers/{id}
Target: `runtime`

**sends** — status `none`
- GET to the absolute 'customer' URL from the POST /orders body, Accept: application/hal+json.
- evidence: openwiki/workflows/order-creation.md#request

**expects** — status `partial`, type `Resource<Customer> (HAL)`, `application/hal+json`

```json
{
  "_links": {
    "self": {
      "href": "http://user/customers/57a98d98e4b00679b4a830af"
    }
  }
}
```
- orders reads _links.self.href and takes the last path segment ([\w-]+$) as customerId; no match -> 500.
- The full customer object is stored in the order and forwarded to payment; its other fields are not named in the wiki.
- evidence: openwiki/workflows/order-creation.md#steps; openwiki/testing/test-strategy.md#mocks-testjson-serverserverpy

### calls: GET http://user/addresses/{id}
Target: `runtime`

**sends** — status `none`
- GET to the absolute 'address' URL from the POST /orders body, Accept: application/hal+json.
- evidence: openwiki/workflows/order-creation.md#request

**expects** — status `partial`, type `Resource<Address> (HAL)`, `application/hal+json`

```json
{
  "_links": {
    "self": {
      "href": "http://user/addresses/57a98d98e4b00679b4a830ad"
    }
  }
}
```
- The full address object is stored in the order and forwarded to payment; its other fields are not named in the wiki.
- evidence: openwiki/workflows/order-creation.md#steps; openwiki/testing/test-strategy.md#mocks-testjson-serverserverpy

### calls: GET http://user/cards/{id}
Target: `runtime`

**sends** — status `none`
- GET to the absolute 'card' URL from the POST /orders body, Accept: application/hal+json.
- evidence: openwiki/workflows/order-creation.md#request

**expects** — status `partial`, type `Resource<Card> (HAL)`, `application/hal+json`

```json
{
  "_links": {
    "self": {
      "href": "http://user/cards/57a98d98e4b00679b4a830ae"
    }
  }
}
```
- The full card object is stored in the order and forwarded to payment; its other fields are not named in the wiki.
- evidence: openwiki/workflows/order-creation.md#steps; openwiki/testing/test-strategy.md#mocks-testjson-serverserverpy

### calls: GET http://cart/carts/{id}/items
Target: `runtime`

**sends** — status `none`
- GET to the absolute 'items' URL from the POST /orders body, Accept: application/json.
- evidence: openwiki/workflows/order-creation.md#request

**expects** — status `partial`, type `List<Item>`, `application/json`

```json
[
  {
    "quantity": 10,
    "unitPrice": 1.99
  }
]
```
- Item may have more fields (stored in the order snapshot); only quantity and unitPrice are named in the wiki.
- evidence: openwiki/workflows/order-creation.md#steps; openwiki/testing/test-strategy.md#mocks-testjson-serverserverpy

## Open questions

- orders: JSON field name of CustomerOrder's Mongo-generated @Id (and whether POST /orders returns HAL or plain JSON) is not stated.
- orders: HAL collection relation key under _embedded for GET /orders and search/customerId is not stated (only item relation 'order'); placeholder <rel> used.
- orders: Spring Data REST paging/sort query params and page metadata are not described.
- orders: inner fields of Customer, Address and Card (fetched from user, forwarded to payment, stored in the order) are not named anywhere in the wiki.
- orders: field name of the decline message in PaymentResponse is not given (only 'authorised').
- orders: Shipment and Item may have fields beyond id/name and quantity/unitPrice; the wiki names only these.
- orders: serialized format of CustomerOrder.date is not stated.
- orders: PUT/PATCH/DELETE /orders/{id} are wiki-only (framework defaults); request/response shapes are assumptions.
- orders: Swagger schemas 'Order' and 'OrdersList' (api-spec/orders.json) are named but their fields are not in the wiki.
