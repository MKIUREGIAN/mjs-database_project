import pytest
from lab.db import connect


@pytest.fixture(scope="session")
def conn():
    try:
        c = connect()
    except Exception as e:
        pytest.skip(f"database not reachable: {e}")
    yield c
    c.close()
