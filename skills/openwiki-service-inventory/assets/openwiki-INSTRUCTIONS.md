# OpenWiki brief: service contract page

Copy this file to `<repo>/openwiki/INSTRUCTIONS.md` before running OpenWiki.

In addition to the usual pages, always write a page at `openwiki/service-contract.md`
with exactly these sections, in this order. Write "None" for an empty section and
"Not determined from source" when the code does not settle it. Back every row with a
Claim that cites the source lines.

1. **Deployables**: each service, worker or UI this repo builds, with its entry point.
   If the repo is a library only, say so and stop.
2. **Network identity**: for each deployable, the hostname or service name other
   services use to reach it (compose service, Kubernetes Service, defaults in config
   or Dockerfile), the port it listens on, and any published port.
3. **Endpoints served**: method, path (parameters as `{name}`), and handler, one
   row each. Put health and metrics endpoints in a separate short list.
4. **Outbound calls**: every call to another network service. Give the target
   exactly as the code builds it (literal URL, config key, env var, or "URL
   supplied at runtime" with where it comes from), the method and path, the client
   library, and the purpose.
5. **Messaging**: every queue, topic or exchange it publishes to or consumes from,
   with broker, routing key and message type.
6. **Infrastructure**: databases, caches, brokers and tracing backends it connects to.
7. **Configuration that changes the above**: env vars, flags and config keys that
   alter hostnames, ports or URLs, with defaults.
