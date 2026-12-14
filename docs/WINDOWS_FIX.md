# Windows SQLite test cleanup fix — December 14, 2026

In `tests/test_dashboard.py`, the test for query-plan transition originally used `with sqlite3.connect(app.DB) as con`. While this commits or rolls back a transaction, it does **not close** the connection. On Windows, `TemporaryDirectory.cleanup()` then failed with `PermissionError: [WinError 32]` because `orders.db` was still open.

The corrected code uses `with app.database() as con`, the application's context manager, which explicitly calls `con.close()` after the transaction. The change is isolated to test code; it does not change the database-index demonstration or operational approval behavior.

## Verify in VS Code PowerShell

```powershell
python -m unittest discover -s tests -v
python demo_run.py
python app.py
```

`python app.py` starts the web server, so the PowerShell prompt intentionally does not return until you press `Ctrl+C`. Open http://localhost:8000 while it is running.

This patch was verified with Python in the packaging environment; rerun the full suite on your own Windows installation to confirm Windows-specific behavior.
