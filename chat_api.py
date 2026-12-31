"""Authenticated access to Squish's two approved chat completion endpoints."""

import os
import urllib.error
import urllib.parse
import urllib.request


_ALLOWED_HOSTS = {"192.168.5.100", "192.168.169.190"}
_PATH = "/v1/chat/completions"


def _validated_url():
    url = os.environ.get("SQUISH_CHAT_URL", "")
    parsed = urllib.parse.urlsplit(url)
    if (
        parsed.scheme != "http"
        or parsed.hostname not in _ALLOWED_HOSTS
        or parsed.port != 8080
        or parsed.path != _PATH
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(
            "SQUISH_CHAT_URL must be http://192.168.5.100:8080/v1/chat/completions "
            "or http://192.168.169.190:8080/v1/chat/completions"
        )
    return url


class _SameOriginRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old, new = urllib.parse.urlsplit(req.full_url), urllib.parse.urlsplit(newurl)
        old_origin = (old.scheme, old.hostname, old.port)
        new_origin = (new.scheme, new.hostname, new.port)
        if old_origin != new_origin:
            raise urllib.error.HTTPError(newurl, code, "cross-origin redirect refused", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def chat_completion(body, timeout=600):
    """POST JSON bytes and return the decoded JSON response."""
    url = _validated_url()
    key = os.environ.get("SQUISH_API_KEY", "")
    if not key:
        raise ValueError("SQUISH_API_KEY must be set")
    request = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        method="POST",
    )
    opener = urllib.request.build_opener(_SameOriginRedirects())
    with opener.open(request, timeout=timeout) as response:
        import json

        return json.load(response)
