# Carbon Optimization Platform — Backend

FastAPI service. See `../docs/DESIGN.md` for full architecture.

```bash
pip install -e ".[dev]"
uvicorn app.main:app --reload
pytest -xvs
ruff check . && mypy app
```
