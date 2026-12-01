# Files

- [Login, Registration and Password Hashing](authentication.md) - How the user service authenticates logins with HTTP Basic credentials and salted SHA-1 hashes, how registration and customer creation store passwords, and the security limitations of this scheme.
- [Domain Model and HATEOAS Links](domain-model-and-hateoas.md) - The User, Address and Card domain types in the users package, which fields are exposed in JSON versus stored in MongoDB, card masking and validation helpers, and how HAL-style _links are generated from the link-domain setting.
