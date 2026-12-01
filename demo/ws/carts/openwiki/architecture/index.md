# Files

- [Service Architecture Overview](overview.md) - Layered design of the Sock Shop carts microservice — Spring MVC controllers, functional Resource/Contents abstractions, DAO interfaces with in-memory fakes, and Spring Data MongoDB repositories — plus how Spring Boot wires them together.
- [MongoDB Persistence](persistence.md) - How the carts service stores carts and items in MongoDB — document shapes, DBRef links from carts to item documents, Spring Data repositories behind DAO adapters, validation on save, client options and connection configuration.
