# Service Map

Generated from OpenWiki wikis by openwiki-service-map on <date>.
Legend: solid arrow = proven, dashed = likely, dotted = candidate.

## Services Overview

| Service | Repo | Hostnames | Port | Kind | Owns data |
|---|---|---|---|---|---|

## Dependency Graph

```mermaid
flowchart LR
  web["web (web-ui repo)"] -->|HTTP| checkout
  checkout -.->|HTTP runtime URL| accounts
  checkout -->|queue: checkout.completed| mailer
```

## Synchronous Calls

| Caller | Callee | Method and path | Status | Checks | Payload | Evidence |
|---|---|---|---|---|---|---|

## Async Communication

| Queue / topic | Producer | Consumer(s) | Broker | Message | Status |
|---|---|---|---|---|---|

## Multi-Service Flows

### <Flow name>
1. [service] entry endpoint → …

## Data Ownership

| Service | Store | Shared? |
|---|---|---|

## How the matching was decided

<aliases used, domain suffixes, runtime URLs resolved, items upgraded or downgraded in review and why>

## Open Questions
