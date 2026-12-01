# Files

- [Catalogue and basket API](catalogue-and-basket.md) - How the front-end proxies catalogue (/inventory, /tags) requests to the inventory service and translates /basket requests into calls on the baskets service, including price lookup, expected statuses and failure behaviour.
- [Orders and checkout flow](orders-and-checkout.md) - End-to-end trace of placing an order from the basket page, how POST /orders assembles customer, address, card and basket links for the orders service, and how order history is listed and viewed.
- [User accounts and authentication API](user-accounts-and-auth.md) - Login, registration, basket merging and customer/address/card proxy routes implemented in api/user/index.js, including how the logged_in cookie is issued and which routes are test-only.
