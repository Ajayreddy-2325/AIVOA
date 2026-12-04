"""Run input parsing tests for text and multipart file requests."""

import asyncio
import json

from starlette.requests import Request

from app.api.runs import _read_input


def _request(body: bytes, content_type: str) -> Request:
    async def receive() -> dict[str, object]:
        return {"type": "http.request", "body": body, "more_body": False}

    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "method": "POST", "path": "/api/runs",
        "headers": [(b"content-type", content_type.encode("ascii"))], "query_string": b"",
        "server": ("test", 80), "client": ("test", 1234),
    }
    return Request(scope, receive)


def test_json_text_request_keeps_selected_kind() -> None:
    request = _request(json.dumps({"text": "synthetic email body", "kind": "email"}).encode(), "application/json")
    assert asyncio.run(_read_input(request)) == ("synthetic email body", "email", None)


def test_multipart_file_upload_parses_without_optional_form_dependency() -> None:
    boundary = "rca-test-boundary"
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"source.eml\"\r\n"
        "Content-Type: message/rfc822\r\n\r\nSubject: Synthetic event\r\n\r\nBody\r\n"
        f"--{boundary}--\r\n"
    ).encode()
    request = _request(body, f"multipart/form-data; boundary={boundary}")
    assert asyncio.run(_read_input(request)) == (b"Subject: Synthetic event\r\n\r\nBody", "email", "source.eml")
