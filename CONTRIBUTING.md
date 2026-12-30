# Contributing

1. Fork the repository and create a feature branch.
2. Keep the stack unchanged (FastAPI + SQLAlchemy + SQLite backend, React + TypeScript + Vite frontend). Do not add paid services.
3. Do not commit secrets, `.env` files, databases, uploads, or generated credential files. `backend/data/initial_admin_credentials.txt` is ignored.
4. Do not fabricate test results or benchmark numbers. Record only measured results and the machine/environment used.

## Checks before a pull request

Backend:

```bash
cd backend
python -m pytest tests/ -q
```

Frontend:

```bash
npm run lint
npm run build
```

Optional benchmark (synthetic data only):

```bash
cd backend
python evaluation/run_benchmark.py
```

## Code guidelines

- Use small, focused changes. Preserve existing history; do not force-push.
- Every new case-scoped endpoint must use `get_case_or_404` and every write endpoint must use `require_write_access`.
- Evidence content is untrusted. Never evaluate or execute it, and keep citations traceable to record ID, evidence ID, and source locator.
- New parsers must enforce size, depth, and entry limits and must reject path traversal and symlinks.
- Add tests for security and forensic behaviour, not only happy paths.
- Update `CHANGELOG.md` for user-visible changes.

## License

By contributing, you agree that your contributions are licensed under the MIT License.
