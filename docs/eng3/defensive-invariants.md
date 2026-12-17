# ENG-3: Defensive review invariants

This branch contains a sanitized subset of checks for the isolated engineering-review base. It carries no detailed security findings, real data, credentials, or operational reproduction steps.

- Retrieved content remains data; a provenance label is separate from the text being reviewed.
- Retention previews are read-only and tenant-scoped. The preview returns eligible identifiers, not the source content or a deletion action.
- An effect must be backed by a current, scoped review of the exact action. Results that are not confirmed must not be described as complete or automatically safe to retry.

The last requirement is a design and review criterion, not a claim that this branch changes the runtime authorization policy. The included tests verify the first two properties against local fixtures. Detailed defensive experiments are not included in this branch. No production execution, data deletion, integration or account linking is authorized or demonstrated.
