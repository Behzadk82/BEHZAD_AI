# BEHZAD_AI Historical Bulk Engine

## Install
From Termux, go to the existing project root and ensure the project environment
has the dependencies already used by BEHZAD_AI (`requests` is normally required
by the existing TSETMC provider).

## First safe test (3 symbols)
```bash
cd /storage/emulated/0/Download01/BEHZAD_AI
python BEHZAD_AI_HISTORICAL_BULK_ENGINE.py --start 1400-01-01 --end 1405-09-30 --limit-symbols 3
```

## Full daily history
```bash
python BEHZAD_AI_HISTORICAL_BULK_ENGINE.py --start 1390-01-01 --end 1405-09-30
```

## Important
- The script expects `database/behzad_ai.sqlite3` and the existing import
  `src.data.service.DataService`.
- If your actual database path differs, pass `--db /exact/path/to/database.sqlite3`.
- It backs up the database before ingestion.
- It uses the existing BEHZAD_AI instrument registry and TsetmcProvider.
- If the registry is empty, it tries the existing market-watch collector.
- It will not guess missing InsCode mappings.
- The script fetches the daily base series. Weekly/monthly/yearly bars should be
  derived from daily records. Intraday data is explicitly not fabricated.
- This is a first integration candidate: run the 3-symbol test first and share
  the final report before running the full-market request. The script has not
  been executed against your Termux database in this environment.
