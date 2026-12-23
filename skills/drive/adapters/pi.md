# Pi adapter for /drive

| Role | Agent | Model tier | Effort |
|---|---|---|---|
| Search | `scout` | Haiku | low |
| Builder | `lean-worker` | Haiku for mechanical edits, Sonnet for implementation and tests | low |
| Spec Steward | `spec-steward` | Sonnet | medium |
| Verifier | `bart-verifier` | strong, on a different family from the Builder | high |
| Diagnosis | `scout` | stronger than the Builder's | high |

- Run `pi --list-models` once per session. Use the newest model of each tier
  that the registry offers, as `provider/id`. Never pass a bare alias such as
  `sonnet`, or an id from memory: an old id still resolves, so it fails silently.
- If a launch is refused, fall back to an older version and say which.
- Pass `model` on every launch, so that no child inherits the session's model.
- To override an agent's effort for one launch, add a suffix:
  `model: "provider/id:medium"`.
- Pass the Builder's model and effort to `drive_gate` (`model`, `thinking`).
