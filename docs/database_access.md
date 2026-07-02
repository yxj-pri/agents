# Database Access

## Current Database

The table agent currently reads:

```text
D:\BaiduSyncdisk\wuxijob\fund_local_demo\instance\funddatabase_demo.sqlite
```

The database exists in the current environment and is about 50 MB. `get_schema` successfully reads both `fund` and `project` metadata.

## Access Mode

`table_agent.db.connect` opens SQLite with a read-only URI:

```text
file:///.../funddatabase_demo.sqlite?mode=ro
```

This gives the bot process a defensive read-only connection. The code path only executes `SELECT`, but read-only mode also prevents accidental writes if future code changes.

## Do We Need a Copy?

For local development and smoke tests, using the current database directly is fine because:

- It is present and readable.
- The table agent now opens it read-only.
- Tests verify schema reads and reject write attempts.

For a long-running WeCom bot, a read-only copy is safer:

- BaiduSync may temporarily lock, replace, or sync the source file.
- Excel import jobs may rewrite the source database.
- A copied snapshot makes bot answers reproducible for a given update time.
- The bot can continue serving while a new database is prepared.

Recommended production pattern:

1. Import or rebuild the source SQLite database outside the bot process.
2. Copy the finished database to a bot-owned path, for example `runtime/funddatabase_current.sqlite`.
3. Open the bot-owned file read-only.
4. Swap snapshots atomically only after the new file passes `get_schema` and smoke tests.

## Validation Commands

```powershell
python -m unittest tests.database_access_test
python -B -m table_agent --tool get_schema --params "{}"
```

