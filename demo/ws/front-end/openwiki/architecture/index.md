# Files

- [Server architecture](overview.md) - How the Node.js/Express front-end server is composed — middleware order, mounted API sub-apps, backend service URL resolution via --domain, error handling, and port configuration.
- [Sessions and customer identity](sessions-and-identity.md) - How the front-end tracks visitors with express-session (in-memory or Redis), the logged_in cookie, how getCustomerId picks the cart/customer key, and how anonymous carts are merged on login or registration.
