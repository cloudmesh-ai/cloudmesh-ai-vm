"""Proxy conftest for unit tests that need integration fixtures.

The original integration fixtures live in ``tests/integration/conftest.py``.  Some
unit tests (e.g., ``test_aws_integration_skip.py``) compute the path to the
integration directory relative to their original location under ``tests/unit``.
Because we reorganised the unit test files into sub‑directories, the relative
path no longer resolves correctly.  This proxy module re‑exports everything from
the real integration conftest so that the import ``tests.unit.integration
…`` succeeds without altering the test logic.
"""

# Re‑export all symbols from the actual integration conftest.  The ``# noqa``
# comments silence lint warnings about wildcard imports – they are safe here
# because this file exists solely as a thin shim.
from tests.integration.conftest import *  # noqa: F403,F401
