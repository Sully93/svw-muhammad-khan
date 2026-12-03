from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.maps import search_places


@pytest.mark.parametrize("status,content,available", [
    (200, [{"type": "text", "text": "test place"}], True),
    (200, [], False),
    (403, [], False),
])
def test_only_successful_maps_results_count_as_hits(status, content, available):
    context = SimpleNamespace(state={})
    session = MagicMock()
    response = session.post.return_value
    response.status_code = status
    response.ok = status == 200
    response.json.return_value = {"result": {"content": content}}
    with patch("app.maps.google.auth.default", return_value=(object(), "test-project")), \
         patch("app.maps.AuthorizedSession") as transport:
        transport.return_value.__enter__.return_value = session
        result = search_places("test", context)
    assert result["available"] is available
    assert context.state["maps_lookup_evidence"] == {
        "http_status": status, "content_items": len(content)
    }
