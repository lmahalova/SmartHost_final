# Persistent SQLite application storage

Commit 06 replaces the in-memory account and apartment stores without changing REST routes or response fields. The existing market listings remain independent.

## Setup

Stop the backend and back up your database before upgrading. With the backend stopped, copy `data/smarthost.db` to a safe location outside the repository. Run `python -m scripts.init_db` to create missing tables, then `python -m uvicorn app.main:app --reload`. The API also initializes the schema at startup. Keep `SMARTHOST_DB_PATH` unchanged between restarts (default `data/smarthost.db`). There is no need to import Kaggle again if it is already imported.

## Behavior

- Accounts retain their salted PBKDF2 password hashes. New IDs use UUIDs with the existing `usr_` prefix.
- New session tokens are random; only their SHA-256 hashes are stored. Sessions expire after seven days and logout removes the session. Previous in-memory tokens are not migrated; log in again.
- Apartment CRUD stores the original API fields, with JSON amenities and nullable superhost status; UUID-based IDs retain the `apt_` prefix. Ownership and role checks remain in the service layer. Duplicate titles per owner are rejected.
- Four demo accounts and six demo apartments are seeded once. `app_metadata` records that seeding occurred so deleting an apartment will not cause it to return on restart. The original demo IDs, credentials and tokens are retained for local course demonstrations.
- The market table is not modified by application initialization. Historical prices remain in unverified dataset units.
- Unsaved records from the previous process-local stores cannot be recovered by this upgrade. The `price_estimates` table remains unused for prediction history.

## Security limitation

This is an educational prototype. Known demo passwords and predefined bearer tokens (including admin) are still accepted. Do not publicly deploy it with demo authentication enabled. Production authentication hardening is a separate task.

## Verification

Run `python -m pytest -q`. Tests use isolated temporary SQLite databases, not the local market database. To manually verify persistence, register a host, create an apartment, stop and restart the backend, and log in again. The apartment must still exist. Delete it and repeat the restart: it must not reappear.
