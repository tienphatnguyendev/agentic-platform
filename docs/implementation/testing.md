# Testing Strategy

Use `PYTHONPATH=platform:backend python3 -m unittest discover -s tests -p 'test_*.py' -v`.

Coverage targets:

- unit tests for shared contracts, state machines, namespace validation, audit mapping, release gates
- integration tests for storage-shaped records, gateway denial, audit events
- e2e tests for the Document Review happy path and pre-model validation failures

The first implementation avoids network dependency installation so tests can run in the local sandbox.
