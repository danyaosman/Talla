import asyncio

from talla.live_diagnostic import PATH, inspect_path, minimal


def test_offline_upgrade_target():
    for full in (True, False):
        current = asyncio.run(inspect_path(False, full))
        beta = asyncio.run(inspect_path(False, full, True))
        candidate = asyncio.run(inspect_path(True, full, True))
        assert current["path"] == "/" + PATH.replace("v1beta", "v1")
        assert beta["path"] == "/" + PATH
        assert candidate == {**current, "path": PATH}
        assert candidate["api_key_auth"] and not candidate["vertex"] and candidate["secure"]
    assert not minimal().tools
