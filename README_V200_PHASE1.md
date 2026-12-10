# Taiwan Stock AI Selection Engine 2.0 — Phase 1 delivery

This delivery adds the TWSE + TPEx data foundation and validation pipeline while retaining V1.9.9.

See `docs/SELECTION_ENGINE_V2_PHASE1.md` for data contracts, eligibility rules, limitations, tests and deployment instructions.

Quick validation:

```bash
python -m unittest discover -s tests -p 'test_v2_*.py' -v
python engines/v2_market_data.py --fixture --min-rows 2
```

Live update:

```bash
python engines/v2_market_data.py --min-rows 300 --min-avg-value 30000000
```

Do not treat `pending_20d_average` instruments as score-eligible. The 20-session liquidity filter is intentionally deferred until historical daily values have been joined and validated.
