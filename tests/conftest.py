import pytest

from lab.config import REPLAY_PORT


@pytest.fixture(scope="session")
def conn():
    """Connection to the main server with the shop database. Tests that use it
    are skipped (not failed) when no server is running, so the pure tests
    still run anywhere."""
    try:
        from lab.db import connect
        c = connect()
        c.cursor().execute("SELECT 1 FROM orders LIMIT 1")
    except Exception as e:
        pytest.skip(f"main server or shop data not available: {e}")
    yield c
    c.close()


@pytest.fixture(scope="session")
def replay_available():
    try:
        from lab.db import connect
        connect(port=REPLAY_PORT, database=None).close()
    except Exception as e:
        pytest.skip(f"replay server not available: {e}")
    return True
