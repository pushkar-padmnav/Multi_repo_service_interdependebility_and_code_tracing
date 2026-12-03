# orders payload samples

Service `orders/orders` (Java / Spring Boot). Field names come from the entity and resource classes (Jackson getter names).

## serves: POST /orders

**accepts** (`NewOrderResource`, application/json). All four fields are required; a null one returns 406.

```json
{
  "customer": "http://user/customers/57a98d98e4b00679b4a830b2",
  "address": "http://user/addresses/57a98d98e4b00679b4a830af",
  "card": "http://user/cards/57a98d98e4b00679b4a830ad",
  "items": "http://carts/carts/57a98d98e4b00679b4a830b2/items"
}
```

**returns** (`CustomerOrder`, HTTP 201)

```json
{
  "id": "57a98d98e4b00679b4a830b8",
  "customerId": "57a98d98e4b00679b4a830b2",
  "customer": {"id": "57a98d98e4b00679b4a830b2", "firstName": "Eve", "lastName": "Berger", "username": "Eve_Berger", "addresses": [], "cards": []},
  "address": {"id": "57a98d98e4b00679b4a830af", "number": "246", "street": "Whitelees Road", "city": "Glasgow", "postcode": "G67 3DL", "country": "United Kingdom"},
  "card": {"id": "57a98d98e4b00679b4a830ad", "longNum": "5953580604423154", "expires": "08/19", "ccv": "959"},
  "items": [{"id": "03fef6ac-1896-4ce8-bd69-b798f85c6e0b", "itemId": "510a0d7e-8e83-4193-b483-e27e09ddc34d", "quantity": 1, "unitPrice": 99.99}],
  "shipment": {"id": "57a98d98e4b00679b4a830b5", "name": "57a98d98e4b00679b4a830b2"},
  "date": "2026-12-03T10:15:30.000+0000",
  "total": 104.98
}
```

`total` = sum(quantity × unitPrice) + 4.99. `id` and `date` are set by the server.

## calls: GET address / customer / card / items (target `runtime`)

The URL is whatever the caller put in the matching field of `POST /orders`. No request body.

- **address**: expects HAL `Resource<Address>`: `id, number, street, city, postcode, country, _links.self.href`
- **customer**: expects HAL `Resource<Customer>`: `id, firstName, lastName, username, addresses, cards, _links.self.href`. The last segment of `_links.self.href` becomes `customerId`.
- **card**: expects HAL `Resource<Card>`: `id, longNum, expires, ccv, _links.self.href`
- **items**: expects a plain JSON array of `Item`

```json
{"id": "57a98d98e4b00679b4a830b2", "firstName": "Eve", "lastName": "Berger", "username": "Eve_Berger", "addresses": [], "cards": [], "_links": {"self": {"href": "http://user/customers/57a98d98e4b00679b4a830b2"}}}
```

```json
[{"id": "03fef6ac-1896-4ce8-bd69-b798f85c6e0b", "itemId": "510a0d7e-8e83-4193-b483-e27e09ddc34d", "quantity": 1, "unitPrice": 99.99}]
```

## calls: POST http://payment/paymentAuth

**sends** (`PaymentRequest`)

```json
{
  "address": {"id": "57a98d98e4b00679b4a830af", "number": "246", "street": "Whitelees Road", "city": "Glasgow", "postcode": "G67 3DL", "country": "United Kingdom"},
  "card": {"id": "57a98d98e4b00679b4a830ad", "longNum": "5953580604423154", "expires": "08/19", "ccv": "959"},
  "customer": {"id": "57a98d98e4b00679b4a830b2", "firstName": "Eve", "lastName": "Berger", "username": "Eve_Berger", "addresses": [], "cards": []},
  "amount": 104.98
}
```

**expects** (`PaymentResponse`). `authorised` false means 406 with `message`.

```json
{"authorised": true, "message": "Payment authorised"}
```

## calls: POST http://shipping/shipping

**sends** (`Shipment`, status partial)

```json
{"name": "57a98d98e4b00679b4a830b2"}
```

**expects** (`Shipment`)

```json
{"id": "57a98d98e4b00679b4a830b5", "name": "57a98d98e4b00679b4a830b2"}
```

## Open questions

- The four GET calls have target `runtime`: the URLs come from the caller's POST /orders body. Sample URLs use hosts user/carts only as examples.
- Shipment: only fields `id` and `name` were confirmed; constructor bodies were not read.
- Whether the user service's HAL customer response embeds addresses/cards inline (`@DBRef` lazy in the entity) cannot be verified from this repo.
