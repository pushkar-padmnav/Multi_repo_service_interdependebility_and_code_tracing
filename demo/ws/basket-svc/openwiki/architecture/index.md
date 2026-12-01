# Files

- [Service Architecture Overview](overview.md) - Layered structure of the baskets Spring Boot service — controllers, the lazy Resource/Contents domain layer, DAO interfaces, and Spring Data MongoDB repositories — with bean wiring and an end-to-end request trace.
- [MongoDB Persistence and Entities](persistence.md) - How baskets and items are stored in MongoDB — the Basket and Item documents, the DBRef link between them, equality semantics, Spring Data repositories, DAO adapters and in-memory fakes, validation, and Mongo client settings.
- [Resource and Contents Abstractions](resource-abstraction.md) - The lazy Supplier/Runnable domain layer between controllers and DAOs — Resource, Contents, HasContents, BasketResource, BasketContentsResource, ItemResource, FoundItem and FirstResultOrDefault — including implicit basket creation, itemId-based lookup, and evaluation pitfalls.
