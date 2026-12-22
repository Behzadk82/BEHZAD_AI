# Stage 09 — source onboarding and operations

The project now includes `scripts/stage09_source_admin.py` so an operator can
register sources, record a human-reviewed rights/access basis, run bounded
checks, and inspect source coverage without writing ad-hoc Python snippets.

Run commands from the BEHZAD_AI root:

```bash
python scripts/stage09_source_admin.py candidates
python scripts/stage09_source_admin.py register --name "Publisher RSS" --type news --url "https://publisher.example/rss"
python scripts/stage09_source_admin.py rights --source-id SOURCE_ID --terms-url "https://publisher.example/terms" --access-basis "Describe the exact permitted access and reuse basis reviewed by the operator." --retention-policy "Describe raw/derived retention and deletion policy."
python scripts/stage09_source_admin.py check --source-id SOURCE_ID --confirm-terms-reviewed
python scripts/stage09_source_admin.py coverage
python scripts/stage09_source_admin.py summary
python scripts/stage09_source_admin.py history --source-id SOURCE_ID --limit 20
```

Replace placeholders with verified values. Do not copy the example domain or
invent a legal basis. `rights` records an operator review; it does not certify
that the source is lawful. `check` requires the explicit
`--confirm-terms-reviewed` attestation and will fail closed if rights metadata
is incomplete. Social APIs additionally require platform-specific rights and
credentials; Telegram aggregation remains blocked unless the narrow
user-consent exception is fully satisfied. Never place secrets in command-line
arguments; configure only the environment variable named in `credential_env`.

`coverage` distinguishes rights review, technical reachability, stale checks,
and stored item/observation counts. A successful HTTP check is not acceptance:
inspect real records, provenance, coverage, duplicates, freshness and quality.
No synthetic data may satisfy Stage 09 acceptance.
