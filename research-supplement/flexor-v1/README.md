# Flexor v1

Flexor turns declared observations into versioned numerical state. It supports finite distributions, linear regression, Gaussian time series and bounded representations. Source events carry provenance so a correction or retraction can change dependent results.

The source tree includes the original implementation, interface tests, mathematical API documentation, schemas, synthetic fixtures and the two original version-0.1 fixtures used for migration. The optional language backend uses a separately installed local Ollama model. Its default transport in this edition is loopback HTTP.

## Run the numerical checks on Linux

From this directory, create a virtual environment with Python 3.11 or newer and run:

```sh
python -m pip install -e . pytest
python -B -m pytest -q tests/interfaces/test_numerics.py tests/interfaces/test_representations.py tests/interfaces/test_engine.py tests/interfaces/test_migration.py
python -B -m flexor_v1 doctor
python -B -m flexor_v1 ingest --store runs/synthetic --file examples/sensor_model.json --world demo --event model
```

The four suites ran on Linux with 57 passing tests. Use the source checkout for replay so schemas and fixtures remain available at their documented paths. Tests write local synthetic receipts under `runs/`. A text-model replay and performance comparison are separate from these numerical checks.

## Sources and dependencies

The v1 implementation was created for this project under its original architecture and mathematical specification. The supplied version-0.1 migration schema and examples come from the project's previous ontology. External mathematical references are credited in [Equations and sources](docs/EQUATIONS_AND_SOURCES.md). The project release license covers the project source and synthetic fixtures. Third-party Python libraries, the SQLite runtime, Ollama and separately obtained models retain their respective notices. This distribution contains no runtime environment, third-party model, third-party paper or recorded model session.
