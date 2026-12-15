# PACKAGE_08_SOURCE_READINESS

Automatic continuation of Stage 08 after the successful unified integration package.

- Adds read-only profiling of real `market_observations` groups and nested numeric field coverage.
- Reports timestamp quality and malformed JSON counts without exposing payload values.
- Produces candidate field paths only; does not infer a target or train automatically.
- Includes an installer with central DB backup, rollback, and the complete Stage 08 test set.
- No new database, no migrations, no synthetic market observations, no Stage 09 work.
- Stage 08 remains IN_PROGRESS until source-backed training/OOS evaluation and server deployment are accepted.
