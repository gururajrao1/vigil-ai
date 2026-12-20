from unittest.mock import Mock

import httpx

from app.config import Settings
from app.ingestion import sources


def test_x_selection_and_author_hash(monkeypatch):
    monkeypatch.setenv("VIGIL_X_PROVIDER", "blipbird")
    monkeypatch.setenv("BLIPBIRD_API_KEY", "new")
    monkeypatch.setenv("TWITTERAPI_IO_KEY", "old")
    monkeypatch.setattr(sources, "settings", Settings())
    page = {"tweets": [{"id": "1", "text": "news", "author": {"id": "example"}},
                       {"id": "2"}], "has_next_page": True, "next_cursor": "unused"}
    get = Mock(return_value=httpx.Response(200, json=page, request=httpx.Request("GET", "https://test.invalid")))
    monkeypatch.setattr(httpx, "get", get)

    posts = sources.crawl_twitter("public news", limit=1)
    assert len(posts) == 1
    assert posts[0]["author"] == sources._hash("example")
    assert posts[0]["body"] == "news"
    assert posts[0]["platform"] == "twitter"
    get.assert_called_once_with(
        "https://api.blipbird.com/twitter/tweet/advanced_search",
        params={"query": "public news", "queryType": "Latest"},
        headers={"X-API-Key": "new"}, timeout=8.0, follow_redirects=False,
    )


def test_missing_credentials_and_legacy_routing(monkeypatch):
    monkeypatch.setenv("TWITTERAPI_IO_KEY", "old")
    monkeypatch.setenv("VIGIL_X_PROVIDER", "blipbird")
    monkeypatch.delenv("BLIPBIRD_API_KEY", raising=False)
    monkeypatch.setattr(sources, "settings", Settings())
    get = Mock(return_value=httpx.Response(410, request=httpx.Request("GET", "https://test.invalid")))
    monkeypatch.setattr(httpx, "get", get)
    assert sources.crawl_twitter("test") == []
    get.assert_not_called()

    monkeypatch.delenv("VIGIL_X_PROVIDER")
    monkeypatch.setenv("BLIPBIRD_API_KEY", "new")
    monkeypatch.setattr(sources, "settings", Settings())
    assert sources.crawl_twitter("test") == []
    assert get.call_count == 1
    assert get.call_args.args[0].startswith("https://api.twitterapi.io/")
    assert get.call_args.kwargs["headers"] == {"X-API-Key": "old"}
