import threading

import pytest

from market_tracker.fake_tiingo import FakeTiingo
from market_tracker.storage import LocalStorage
from market_tracker.tiingo import TiingoClient


@pytest.fixture
def storage(tmp_path):
    return LocalStorage(tmp_path)


@pytest.fixture
def api():
    server = FakeTiingo()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def client(api):
    return TiingoClient(api_key="test-key", base_url=api.url, sleep=lambda seconds: None)
