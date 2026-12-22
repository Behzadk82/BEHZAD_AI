BEHZAD_AI STAGE 01 - CODE 96

Run in Termux:
  cd ~/storage/downloads || exit 1
  unzip -o BEHZAD_AI_STAGE01_NETWORK_RECOVERY_CODE96.zip
  python INSTALL_STAGE01_NETWORK_RECOVERY.py
  cd ~/storage/downloads/BEHZAD_AI || exit 1
  python scripts/stage01_network_recovery_diagnostic.py

Read-only diagnostic. It tests system DNS, DNS-over-HTTPS fallback (Cloudflare/Google), and HTTPS reachability for the two Codal hosts. It does not modify SQLite, apply any migration, register feeds, invent RSS URLs, or ingest market data. DNS-over-HTTPS requires outbound HTTPS access. A failure at all resolvers indicates a device/network issue, not a project-code defect.

no migration is applied.
