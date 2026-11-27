"""Framework-agnostic optimization engine (PRD §10, §11.2).

This package deliberately avoids importing FastAPI or psycopg so solver models,
validators, ALNS, repair, diagnostics, and baselines stay deterministic, testable,
and reproducible from canonical `InstanceDTO` snapshots.
"""
