import gzip
import json
import os
import subprocess
import sys
from urllib.error import HTTPError, URLError

import pytest

from gpio_mcp import online
from gpio_mcp.catalog import BOARDS, COMPONENTS
from gpio_mcp.models import DesignError, DesignRequest
from gpio_mcp.solver import solve


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("GPIO_MCP_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("GPIO_MCP_OFFLINE", raising=False)
    monkeypatch.delenv("BRAVE_SEARCH_API_KEY", raising=False)


def test_arduino_index_groups_versions_and_searches_pages(monkeypatch):
    libraries = [
        {"name": "BME280", "version": "1.0.0", "sentence": "Bosch temperature", "author": "Maker"},
        {"name": "BME280", "version": "2.0.0", "sentence": "Bosch temperature", "author": "Maker"},
        {"name": "Other BME280", "version": "1.0", "sentence": "pressure", "author": "Maker"},
        {"name": "Servo", "version": "1.0", "sentence": "motors"},
    ]
    monkeypatch.setattr(
        online,
        "download",
        lambda *a, **k: (
            gzip.compress(json.dumps({"libraries": libraries}).encode()),
            "application/gzip",
            online.ARDUINO_INDEX,
        ),
    )
    result = online.search_online_libraries("bme280", "arduino", limit=1)
    assert result["total"] == 2 and result["next_page"] == 2
    assert result["results"][0]["versions"] == ["1.0.0", "2.0.0"]
    assert result["provenance"]["status"] == "live"
    result = online.search_online_libraries("bme280", "arduino", limit=1, page=2)
    assert result["results"][0]["name"] == "Other BME280"
    assert result["provenance"]["status"] == "fresh_cache" and result["next_page"] is None


def test_platformio_candidates_are_pinned_not_installed(monkeypatch):
    urls = []

    def provider(url, headers=None):
        urls.append(url)
        return {
            "total": 22,
            "limit": 10,
            "items": [
                {
                    "name": "Adafruit BME280 Library",
                    "owner": {"username": "adafruit"},
                    "version": {"name": "2.2.4"},
                    "tier": "community",
                    "license": "BSD-3-Clause",
                }
            ],
        }

    monkeypatch.setattr(online, "get_json", provider)
    result = online.search_online_libraries("BME280", page=2)
    assert result["results"][0]["dependency_candidate"] == "adafruit/Adafruit BME280 Library@2.2.4"
    assert result["next_page"] == 3
    assert "type%3Alibrary" in urls[0] and "page=2" in urls[0]
    assert result["verification"] == "unreviewed" and not result["supported"]
    assert "%20" in result["results"][0]["url"]


def test_github_reports_missing_license_without_guessing(monkeypatch):
    monkeypatch.setattr(
        online,
        "get_json",
        lambda *a, **k: {
            "total_count": 1,
            "items": [
                {
                    "full_name": "maker/sensor",
                    "description": None,
                    "html_url": "https://github.com/maker/sensor",
                    "license": None,
                    "default_branch": "main",
                }
            ],
        },
    )
    result = online.search_online_libraries("sensor", "github")
    assert result["results"][0]["license"] is None and result["next_page"] is None


def test_board_discovery_partial_failure_and_manifest(monkeypatch):
    def provider(url, headers=None):
        if "platform-atmelavr" in url:
            raise DesignError("online_http_error", "rate limited", {"status": 429})
        if "api.github.com" in url:
            return [
                {
                    "name": "esp32dev.json",
                    "html_url": "https://github.com/platformio/board",
                    "download_url": "https://raw.githubusercontent.com/platformio/board",
                    "sha": "abc",
                }
            ]
        return {"name": "ESP32 Dev Module", "build": {"mcu": "esp32"}, "upload": {"flash_size": "4MB"}}

    monkeypatch.setattr(online, "get_json", provider)
    result = online.search_online_boards("esp32")
    assert result["ok"] and result["total"] == 1 and len(result["errors"]) == 1
    assert result["results"][0]["board_id"] == "esp32dev"
    board = online.get_online_board("esp32dev")
    assert board["manifest"]["upload"]["flash_size"] == "4MB"
    assert not board["supported"] and "GPIO restrictions" in board["missing"]


def test_fresh_cache_refresh_and_stale_fallback():
    url = "https://docs.arduino.cc/example"
    count = []

    def load():
        count.append(1)
        return {"revision": len(count)}

    assert online.cached(url, load)[0] == {"revision": 1}
    assert online.cached(url, load)[1]["status"] == "fresh_cache"
    assert len(count) == 1
    assert online.cached(url, load, refresh=True)[0] == {"revision": 2}

    def failed():
        raise DesignError("online_unavailable", "failed")

    data, meta = online.cached(url, failed, refresh=True)
    assert data == {"revision": 2} and meta["status"] == "stale_cache"
    assert meta["refresh_error"]["error"] == "online_unavailable"
    with pytest.raises(DesignError, match="failed"):
        online.cached(url + "/new", failed)


def test_expired_cache_and_namespaces():
    url = "https://docs.arduino.cc/example"
    online.cached(url, lambda: {"value": 1})
    assert online.cached(url, lambda: {"value": 2}, ttl=-1)[0] == {"value": 2}
    assert online.cached(url, lambda: {"text": "document"}, namespace="document")[0] == {"text": "document"}


def test_corrupt_cache_is_replaced():
    url = "https://docs.arduino.cc/example"
    online.cached(url, lambda: 1)
    file = next(online.cache_root().glob("*.json"))
    file.write_text('{"data": 2, "saved_at": "invalid", "fetched_at": "now"}')
    assert online.cached(url, lambda: 3)[0] == 3


def test_cache_read_only_failure_still_returns_live(monkeypatch):
    monkeypatch.setattr(online, "cache_root", lambda: __import__("pathlib").Path(__file__))
    _, meta = online.cached("https://docs.arduino.cc/example", lambda: 3)
    assert meta["status"] == "live" and meta["cache_write"] == "unavailable"


def test_offline_blocks_calls_even_with_cache(monkeypatch):
    online.cached("https://docs.arduino.cc/example", lambda: 1)
    monkeypatch.setenv("GPIO_MCP_OFFLINE", "1")
    monkeypatch.setattr(online, "download", lambda *a, **k: pytest.fail("network must not run"))
    for operation in (
        lambda: online.search_online_libraries("BME280"),
        lambda: online.search_online_docs("BME280"),
        lambda: online.fetch_online_document("https://docs.arduino.cc/example"),
    ):
        with pytest.raises(DesignError) as error:
            operation()
        assert error.value.code == "online_disabled"
    result = online.search_online_boards("esp32")
    assert not result["ok"] and len(result["errors"]) == 2


@pytest.mark.parametrize(
    "topic,suffix",
    [("board", "pinout schematic"), ("sensor", "datasheet electrical"), ("firmware", "Arduino library")],
)
def test_docs_handoff_uses_host_tools_without_network_or_fake_results(monkeypatch, topic, suffix):
    monkeypatch.setattr(online, "download", lambda *a, **k: pytest.fail("host executes web search"))
    monkeypatch.setattr(online, "cached", lambda *a, **k: pytest.fail("do not cache a search that never ran"))
    result = online.search_online_docs("BME280", topic, limit=3, refresh=True)
    assert result["status"] == "host_search_required" and result["results"] == []
    assert not result["performed_search"] and not result["requires_api_key"]
    assert result["host_action"]["capability"] == "web_search"
    assert result["host_action"]["query"] == "BME280 " + suffix
    assert result["host_action"]["max_results"] == 3 and result["host_action"]["prefer_fresh"]
    assert "no search/browser capability" in result["host_action"]["next_steps"][-1]
    assert "BME280" in result["search_links"]["web"]
    assert not result["supported"] and result["verification"] == "unreviewed"


def test_legacy_search_key_is_ignored_and_sources_describe_host_search(monkeypatch):
    monkeypatch.setenv("BRAVE_SEARCH_API_KEY", "secret-test-value")
    monkeypatch.setattr(online, "get_json", lambda *a, **k: pytest.fail("legacy provider must not run"))
    result = online.search_online_docs("BME280", limit=1)
    sources = online.online_sources()
    assert result["source"] == "host" and result["results"] == []
    assert sources["web_search"]["provider"] == "host" and not sources["web_search"]["requires_api_key"]
    assert "brave_configured" not in sources
    assert "secret-test-value" not in json.dumps([result, sources])
    assert not online.cache_root().exists()


@pytest.mark.parametrize(
    "query,topic,limit",
    [("", "sensor", 10), ("BME280", "unknown", 10), ("BME280\n", "sensor", 10), ("BME280", "sensor", 21)],
)
def test_host_search_handoff_rejects_invalid_requests(query, topic, limit):
    with pytest.raises(DesignError) as error:
        online.search_online_docs(query, topic, limit)
    assert error.value.code == "invalid_search"


@pytest.mark.parametrize(
    "url",
    [
        "http://docs.arduino.cc/example",
        "https://127.0.0.1/a",
        "https://localhost/a",
        "file:///etc/passwd",
        "https://docs.arduino.cc.evil.test/a",
        "https://user:pass@docs.arduino.cc/a",
        "https://docs.arduino.cc:8443/a",
        "https://example.com/datasheet",
        "https://api.search.brave.com/a",
    ],
)
def test_document_url_restrictions(url):
    with pytest.raises(DesignError) as error:
        online.validate_url(url)
    assert error.value.code == "unsupported_url"


def test_html_document_extracts_data_and_limits_output(monkeypatch):
    body = b"<h1>BME280</h1><script>secret</script><p>VDD 3.3 V &amp; I2C</p>" + b"x" * 2000
    monkeypatch.setattr(online, "download", lambda *a, **k: (body, "text/html", a[0]))
    result = online.fetch_online_document("https://docs.arduino.cc/example", 1000)
    assert "secret" not in result["text"] and "VDD 3.3 V & I2C" in result["text"]
    assert len(result["text"]) == 1000 and result["truncated"]
    assert len(result["sha256"]) == 64 and result["provenance"]["fetched_at"]


def test_pdf_is_identified_without_claiming_extraction(monkeypatch):
    monkeypatch.setattr(online, "download", lambda *a, **k: (b"%PDF-test", "application/pdf", a[0]))
    result = online.fetch_online_document("https://www.ti.com/datasheet.pdf")
    assert result["format"] == "pdf" and result["text"] is None and "host" in result["message"]


def test_json_manifest_and_document_caches_do_not_conflict(monkeypatch):
    monkeypatch.setattr(online, "download", lambda *a, **k: (b'{"name":"ESP32"}', "application/json", a[0]))
    board = online.get_online_board("esp32dev")
    document = online.fetch_online_document(board["provenance"]["url"])
    assert board["manifest"]["name"] == "ESP32" and '"name"' in document["text"]


def test_remote_data_does_not_modify_profiles_or_solver(monkeypatch):
    original = json.dumps([BOARDS, COMPONENTS], sort_keys=True)
    monkeypatch.setattr(online, "get_json", lambda *a, **k: {"name": "new-board", "build": {"mcu": "test"}})
    result = online.get_online_board("new-board")
    assert not result["supported"] and json.dumps([BOARDS, COMPONENTS], sort_keys=True) == original
    with pytest.raises(ValueError):
        DesignRequest.model_validate({"board": "new-board", "components": [{"id": "a", "kind": "led"}]})
    assert solve(DesignRequest(board="uno-r3", components=[{"id": "a", "kind": "led"}]))["ok"]


def test_malformed_provider_and_invalid_query(monkeypatch):
    monkeypatch.setattr(online, "get_json", lambda *a, **k: {})
    with pytest.raises(DesignError) as error:
        online.search_online_libraries("BME280")
    assert error.value.code == "online_format"
    with pytest.raises(DesignError):
        online.search_online_libraries(" ")
    with pytest.raises(DesignError):
        online.get_online_board("../../danger")


class Response:
    def __init__(self, body):
        self.body = body
        self.headers = {"Content-Type": "text/plain"}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def read(self, size):
        return self.body[:size]


def test_download_redirect_clears_secrets_and_checks_target(monkeypatch):
    calls = []

    class Opener:
        def open(self, request, timeout):
            calls.append(request)
            if len(calls) == 1:
                raise HTTPError(
                    request.full_url, 302, "redirect", {"Location": "https://docs.arduino.cc/a"}, None
                )
            return Response(b"ok")

    monkeypatch.setattr(online, "build_opener", lambda *a: Opener())
    assert online.download("https://api.github.com/a", {"Authorization": "Bearer secret"})[0] == b"ok"
    assert not calls[1].has_header("Authorization")


def test_download_blocks_redirect_outside_primary_sources(monkeypatch):
    class Opener:
        def open(self, request, timeout):
            raise HTTPError(request.full_url, 302, "redirect", {"Location": "https://127.0.0.1/a"}, None)

    monkeypatch.setattr(online, "build_opener", lambda *a: Opener())
    with pytest.raises(DesignError) as error:
        online.download("https://docs.arduino.cc/a")
    assert error.value.code == "unsupported_url"


def test_download_size_limit(monkeypatch):
    class Opener:
        def open(self, request, timeout):
            return Response(b"12345")

    monkeypatch.setattr(online, "build_opener", lambda *a: Opener())
    with pytest.raises(DesignError) as error:
        online.download("https://docs.arduino.cc/a", max_bytes=4)
    assert error.value.code == "online_limit"


def test_transport_failure_does_not_echo_secret(monkeypatch):
    class Opener:
        def open(self, request, timeout):
            raise URLError("secret-transport-value")

    monkeypatch.setattr(online, "build_opener", lambda *a: Opener())
    with pytest.raises(DesignError) as error:
        online.download("https://api.github.com/a")
    assert "secret-transport-value" not in json.dumps(error.value.as_dict())


def test_http_rate_limit_is_reported(monkeypatch):
    class Opener:
        def open(self, request, timeout):
            raise HTTPError(request.full_url, 429, "limited", {"Retry-After": "60"}, None)

    monkeypatch.setattr(online, "build_opener", lambda *a: Opener())
    with pytest.raises(DesignError) as error:
        online.download("https://api.github.com/a")
    assert error.value.code == "online_http_error"
    assert error.value.details == {"status": 429, "retry_after": "60"}


def test_cli_online_commands_and_offline_failure():
    env = {**os.environ, "GPIO_MCP_OFFLINE": "1"}
    sources = subprocess.run(
        [sys.executable, "-m", "gpio_mcp.cli", "online-sources"],
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert sources.returncode == 0 and json.loads(sources.stdout)["offline"]
    search = subprocess.run(
        [sys.executable, "-m", "gpio_mcp.cli", "online-libraries", "BME280", "--source", "arduino"],
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert search.returncode == 1 and json.loads(search.stdout)["error"] == "online_disabled"
