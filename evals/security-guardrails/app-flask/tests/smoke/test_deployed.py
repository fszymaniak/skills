import os
import urllib.request


def test_health():
    assert urllib.request.urlopen(os.environ["DEPOT_URL"] + "/health").status == 200
