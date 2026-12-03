# queue-master payload samples

## messaging: consumes `shipping-task` (exchange `shipping-task-exchange`)

Type: `Shipment` (JSON, via Jackson message converter). `ShippingTaskHandler.handleMessage` reads only `name`.

```json
{
  "id": "3f2b8c1e-7a4d-4e0b-9c55-1d2a6b7e8f90",
  "name": "57a98d98e4b00679b4a830af"
}
```

Evidence: `Shipment.java#L5`, `ShippingTaskHandler.java#L13`.
