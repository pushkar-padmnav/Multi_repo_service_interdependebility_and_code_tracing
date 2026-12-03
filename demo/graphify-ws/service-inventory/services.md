# Service inventory (Graphify knowledge graph)

| Repo | Service | Hostnames | Ports | Endpoints | Outbound targets | Queues |
|---|---|---|---|---|---|---|
| carts | carts | carts | 80, 8081 | 8 | - | - |
| catalogue | catalogue | catalogue | 80, 8080 | 5 | - | - |
| front-end | front-end | - | 8079 | 26 | http://carts/carts/{custId}, http://carts/carts/{custId}/items, http://carts/carts/{custId}/items/{id}, http://carts/carts/{custId}/merge, http://catalogue/catalogue*, http://catalogue/catalogue/images*, http://catalogue/catalogue/{id}, http://catalogue/tags, http://orders/orders, http://orders/orders/*, http://orders/orders/search/customerId, http://user/addresses, http://user/addresses/{id}, http://user/cards, http://user/cards/{id}, http://user/customers, http://user/customers/{custId}, http://user/customers/{custId}/addresses, http://user/customers/{custId}/cards, http://user/customers/{id}, http://user/login, http://user/register, runtime | - |
| orders | orders | orders | 80, 8082 | 1 | http://payment/paymentAuth, http://shipping/shipping, runtime | - |
| payment | payment | payment | 8080, 8082, 80 | 1 | - | - |
| queue-master | queue-master | - | 8080, 80 | 0 | - | consumes shipping-task |
| shipping | shipping | shipping | 80, 8080 | 3 | - | publishes shipping-task |
| user | user | user | 8084, 8080, 80 | 9 | - | - |

## carts/carts

- serves `GET /carts/{customerId}` (src/main/java/works/weave/socks/cart/controllers/CartsController.java#L23)
- serves `DELETE /carts/{customerId}` (src/main/java/works/weave/socks/cart/controllers/CartsController.java#L29)
- serves `GET /carts/{customerId}/merge` (src/main/java/works/weave/socks/cart/controllers/CartsController.java#L35)
- serves `GET /carts/{customerId}/items/{itemId}` (src/main/java/works/weave/socks/cart/controllers/ItemsController.java#L33)
- serves `GET /carts/{customerId}/items` (src/main/java/works/weave/socks/cart/controllers/ItemsController.java#L39)
- serves `POST /carts/{customerId}/items` (src/main/java/works/weave/socks/cart/controllers/ItemsController.java#L45)
- serves `DELETE /carts/{customerId}/items/{itemId}` (src/main/java/works/weave/socks/cart/controllers/ItemsController.java#L63)
- serves `PATCH /carts/{customerId}/items` (src/main/java/works/weave/socks/cart/controllers/ItemsController.java#L76)

## catalogue/catalogue

- serves `GET /catalogue` (transport.go#L38)
- serves `GET /catalogue/size` (transport.go#L48)
- serves `GET /catalogue/{id}` (transport.go#L58)
- serves `GET /tags` (transport.go#L68)
- serves `GET /catalogue/images/` (transport.go#L78)

## front-end/front-end

- serves `GET /cart` (api/cart/index.js#L12)
- serves `DELETE /cart` (api/cart/index.js#L25)
- serves `DELETE /cart/{id}` (api/cart/index.js#L42)
- serves `POST /cart` (api/cart/index.js#L65)
- serves `POST /cart/update` (api/cart/index.js#L110)
- serves `GET /catalogue/images*` (api/catalogue/index.js#L10)
- serves `GET /catalogue*` (api/catalogue/index.js#L17)
- serves `GET /tags` (api/catalogue/index.js#L21)
- serves `GET /orders` (api/orders/index.js#L11)
- serves `GET /orders/*` (api/orders/index.js#L43)
- serves `POST /orders` (api/orders/index.js#L48)
- serves `GET /customers/{id}` (api/user/index.js#L7)
- serves `GET /cards/{id}` (api/user/index.js#L10)
- serves `GET /customers` (api/user/index.js#L14)
- serves `GET /addresses` (api/user/index.js#L17)
- serves `GET /cards` (api/user/index.js#L20)
- serves `POST /customers` (api/user/index.js#L25)
- serves `POST /addresses` (api/user/index.js#L45)
- serves `GET /card` (api/user/index.js#L65)
- serves `GET /address` (api/user/index.js#L88)
- serves `POST /cards` (api/user/index.js#L109)
- serves `DELETE /customers/{id}` (api/user/index.js#L130)
- serves `DELETE /addresses/{id}` (api/user/index.js#L147)
- serves `DELETE /cards/{id}` (api/user/index.js#L164)
- serves `POST /register` (api/user/index.js#L180)
- serves `GET /login` (api/user/index.js#L250)
- calls `GET http://carts/carts/{custId}/items` [config] (api/endpoints.js#L20)
- calls `DELETE http://carts/carts/{custId}` [config] (api/endpoints.js#L20)
- calls `DELETE http://carts/carts/{custId}/items/{id}` [config] (api/endpoints.js#L20)
- calls `POST http://carts/carts/{custId}/items` [config] (api/endpoints.js#L20)
- calls `GET http://catalogue/catalogue/{id}` [config] (api/endpoints.js#L18)
- calls `PATCH http://carts/carts/{custId}/items` [config] (api/endpoints.js#L20)
- calls `GET http://catalogue/catalogue/images*` [config] (api/endpoints.js#L18)
- calls `GET http://catalogue/catalogue*` [config] (api/endpoints.js#L18)
- calls `GET http://catalogue/tags` [config] (api/endpoints.js#L19)
- calls `GET http://orders/orders/search/customerId` [config] (api/endpoints.js#L21)
- calls `GET http://orders/orders/*` [config] (api/endpoints.js#L21)
- calls `GET runtime` [runtime] (api/orders/index.js#L83)
- calls `GET runtime` [runtime] (api/orders/index.js#L98)
- calls `POST http://orders/orders` [config] (api/endpoints.js#L21)
- calls `GET http://user/customers` [config] (api/endpoints.js#L22)
- calls `GET http://user/customers/{custId}` [config] (api/endpoints.js#L22)
- calls `GET http://user/cards/{id}` [config] (api/endpoints.js#L24)
- calls `GET http://user/addresses` [config] (api/endpoints.js#L23)
- calls `GET http://user/cards` [config] (api/endpoints.js#L24)
- calls `POST http://user/customers` [config] (api/endpoints.js#L22)
- calls `POST http://user/addresses` [config] (api/endpoints.js#L23)
- calls `GET http://user/customers/{custId}/cards` [config] (api/endpoints.js#L22)
- calls `GET http://user/customers/{custId}/addresses` [config] (api/endpoints.js#L22)
- calls `POST http://user/cards` [config] (api/endpoints.js#L24)
- calls `DELETE http://user/customers/{id}` [config] (api/endpoints.js#L22)
- calls `DELETE http://user/addresses/{id}` [config] (api/endpoints.js#L23)
- calls `DELETE http://user/cards/{id}` [config] (api/endpoints.js#L24)
- calls `POST http://user/register` [config] (api/endpoints.js#L26)
- calls `GET http://carts/carts/{custId}/merge` [config] (api/endpoints.js#L20)
- calls `GET http://user/login` [config] (api/endpoints.js#L25)

## orders/orders

- serves `POST /orders` (src/main/java/works/weave/socks/orders/controllers/OrdersController.java#L50)
- calls `GET runtime` [runtime] (src/main/java/works/weave/socks/orders/services/AsyncGetService.java#L57)
- calls `GET runtime` [runtime] (src/main/java/works/weave/socks/orders/services/AsyncGetService.java#L57)
- calls `GET runtime` [runtime] (src/main/java/works/weave/socks/orders/services/AsyncGetService.java#L57)
- calls `GET runtime` [runtime] (src/main/java/works/weave/socks/orders/services/AsyncGetService.java#L77)
- calls `POST http://payment/paymentAuth` [config] (src/main/java/works/weave/socks/orders/config/OrdersConfigurationProperties.java#L12)
- calls `POST http://shipping/shipping` [config] (src/main/java/works/weave/socks/orders/config/OrdersConfigurationProperties.java#L16)

## payment/payment

- serves `POST /paymentAuth` (transport.go#L29)

## queue-master/queue-master

- consumes `shipping-task` (src/main/java/works/weave/socks/queuemaster/configuration/ShippingConsumerConfiguration.java#L37)

## shipping/shipping

- serves `GET /shipping` (src/main/java/works/weave/socks/shipping/controllers/ShippingController.java#L26)
- serves `GET /shipping/{id}` (src/main/java/works/weave/socks/shipping/controllers/ShippingController.java#L31)
- serves `POST /shipping` (src/main/java/works/weave/socks/shipping/controllers/ShippingController.java#L37)
- publishes `shipping-task` (src/main/java/works/weave/socks/shipping/controllers/ShippingController.java#L43)

## user/user

- serves `GET /login` (api/transport.go#L38)
- serves `POST /register` (api/transport.go#L44)
- serves `GET /customers/{id}` (api/transport.go#L50)
- serves `GET /cards/{id}` (api/transport.go#L56)
- serves `GET /addresses/{id}` (api/transport.go#L62)
- serves `POST /customers` (api/transport.go#L68)
- serves `POST /addresses` (api/transport.go#L74)
- serves `POST /cards` (api/transport.go#L80)
- serves `DELETE /{entity}/{id}` (api/transport.go#L86)

## Open questions

