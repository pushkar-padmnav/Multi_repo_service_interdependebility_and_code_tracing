# Map Verification

Checked <n> calls and <n> queues against their sample payloads on <date>.

| Scenario | Count |
|---|---|

## Corrections made

| Call | Was | Now | Why (evidence) |
|---|---|---|---|

## Needs a human

### 1. <caller> <METHOD> <target><path>
**Question:** which service does this call reach?

| Option | Name evidence | Payload fit | Notes |
|---|---|---|---|
| A. <service> <endpoint> | hostname `x` stated in <page> | 1.00 on `amount`, `authorised` | |
| B. <service> <endpoint> | none | 1.00 | lookalike: same fields |

**What would settle it:** <e.g. the deployment file that defines host `x`>

## Warnings kept

## Not payload-checked
<calls with no body on either side, or only common fields>
