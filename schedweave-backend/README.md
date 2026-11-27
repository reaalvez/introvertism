# SchedWeave Backend

FastAPI + PostgreSQL 19 + AES-256-GCM modular monolith and solver worker scaffold for **SchedWeave** (PRMSU Sta. Cruz), aligned with `schedweave-docs/SchedWeave_PRD_v2.1.md`.

## Security & Data Encryption

All domain and personal data stored in PostgreSQL is encrypted at the application boundary using **AES-256-GCM** (`app/core/crypto.py`):

- Fresh 96-bit CSPRNG nonce per encryption call (`os.urandom(12)`).
- Authenticated Associated Data (`AAD`) binds every ciphertext envelope to `(table, column, record_id)` to prevent cross-row/column ciphertext substitution.
- HKDF-SHA256 derives isolated data-encryption and blind-index keys from the 256-bit master key (`DATA_ENCRYPTION_KEY`).
- Multi-key rotation supported via `DATA_ENCRYPTION_KEY_ID` and `DATA_ENCRYPTION_KEYRING`.
- Keyed HMAC-SHA256 blind indexes (`*_blind_idx`) enable exact-match lookups and `UNIQUE` constraints on encrypted identifiers without storing plaintext.

## Architecture Overview (PRD §11–§13)

```text
schedweave-backend/
├── app/
│   ├── main.py                  # FastAPI app factory, CORS, lifespan, exception handlers
│   ├── core/                    # Settings, AES-256-GCM crypto, RBAC, logging, exceptions
│   ├── db/                      # psycopg 3 connection layer, migration runner, encrypted SQL schema
│   ├── schemas/                 # Pydantic v2 contracts (identity, catalog, solver, repair, exports, etc.)
│   ├── repositories/            # Encrypted PostgreSQL repository base and data-access layer
│   ├── services/                # Domain services, audit chain, import/export, solver orchestration
│   ├── solver/                  # Framework-agnostic optimization engine (DTOs, validator, CP-SAT, ALNS, repair, diagnostics, baselines)
│   ├── worker/                  # Separate bounded solver worker polling the PostgreSQL durable job queue
│   └── api/                     # Versioned /api/v1 endpoints matching PRD §13 + full domain CRUD
└── tests/                       # Crypto, health, and route contract tests
```

## Local Development

1. Copy `.env.example` to `.env` inside `schedweave-backend/` and set `DATABASE_URL` and a generated 32-byte `DATA_ENCRYPTION_KEY`:
   ```powershell
   .\.venv\Scripts\python.exe -c "from app.core.crypto import generate_key_b64; print(generate_key_b64())"
   ```
2. Create the local PostgreSQL database:
   ```powershell
   & "C:\Program Files\PostgreSQL\19\bin\createdb.exe" -U postgres schedweave
   ```
3. Apply the baseline SQL schema and seed encrypted PRMSU pilot data:
   ```powershell
   $env:PYTHONPATH = "schedweave-backend"
   .\.venv\Scripts\python.exe -m app.db.seed
   ```
   *(Local dev accounts use password `SchedWeave!2026`: `admin@prmsu.edu.ph`, `coordinator@prmsu.edu.ph`, `msantos@prmsu.edu.ph`, `researcher@prmsu.edu.ph`.)*
4. Start the FastAPI server:
   ```powershell
   .\.venv\Scripts\uvicorn.exe app.main:app --app-dir schedweave-backend --reload --port 8000
   ```
5. Start the isolated solver worker (in a separate terminal once solver execution is implemented):
   ```powershell
   .\.venv\Scripts\python.exe -m app.worker.runner
   ```
6. Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`
