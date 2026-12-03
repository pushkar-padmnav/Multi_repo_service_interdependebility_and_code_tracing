# shipping payloads

## GET /shipping

- accepts: none
- returns (text/plain): `GET ALL Shipping Resource.`

## GET /shipping/{id}

- accepts: path param `id` (no body)
- returns (text/plain): `GET Shipping Resource with id: 3f1c2a9e-7b1d-4c55-9a0e-1d2b3c4d5e6f`

## POST /shipping

accepts (`Shipment`, nothing required):

```json
{"id": "3f1c2a9e-7b1d-4c55-9a0e-1d2b3c4d5e6f", "name": "user-order-1042"}
```

returns (HTTP 201, echo of the request):

```json
{"id": "3f1c2a9e-7b1d-4c55-9a0e-1d2b3c4d5e6f", "name": "user-order-1042"}
```

## publishes `shipping-task` (rabbitmq)

message (`Shipment`):

```json
{"id": "3f1c2a9e-7b1d-4c55-9a0e-1d2b3c4d5e6f", "name": "user-order-1042"}
```

Open question: the RabbitTemplate message converter was not inspected, so the wire format is unconfirmed.
