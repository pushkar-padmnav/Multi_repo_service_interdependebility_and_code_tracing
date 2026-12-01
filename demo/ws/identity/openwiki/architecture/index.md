# Files

- [HTTP API and Request Flow](http-api.md) - REST routes exposed by the user service, how requests are decoded into go-kit endpoint requests, how responses are shaped into HAL-style JSON, and how errors map to HTTP status codes.
- [Service Architecture and Startup](overview.md) - How the user microservice is layered with go-kit (service, service middlewares, endpoints, HTTP transport, HTTP middleware), how main.go wires and starts it, and how the Go packages depend on one another.
- [Persistence Layer and MongoDB Backend](persistence.md) - The db package's pluggable Database registry and DefaultDb facade, and the MongoDB implementation that stores customers, addresses and cards in separate collections linked by ObjectId arrays.
