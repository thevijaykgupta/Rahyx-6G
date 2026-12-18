import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND = os.path.join(ROOT, "backend")
for p in (ROOT, BACKEND):
    if p not in sys.path:
        sys.path.insert(0, p)


@pytest.fixture(scope="session")
def api_module():
    import api
    return api


@pytest.fixture(scope="session")
def client(api_module):
    from fastapi.testclient import TestClient
    return TestClient(api_module.app)
