# Files

- [Catalog Data Model and Queries](catalog-queries.md) - How the inventory service models lamps and tags, the MySQL schema it reads, how List/Count/Get/Tags/Health build SQL, filter by tag, paginate in memory, and map database failures to service errors.
- [Request Pipeline and Service Wiring](request-pipeline.md) - How cmd/inventorysvc wires the go-kit layers — service, logging middleware, traced endpoints, circuit-breaking HTTP handlers, Prometheus instrumentation — and how requests, errors, and shutdown flow through them.
