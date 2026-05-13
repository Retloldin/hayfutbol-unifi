from __future__ import annotations

import json
import ssl
from http.cookiejar import CookieJar
from typing import Any
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener


class HttpClient:
    def __init__(self, verify_tls: bool = True):
        self._headers: dict[str, str] = {}
        handlers = [HTTPCookieProcessor(CookieJar())]
        if not verify_tls:
            handlers.append(_insecure_https_handler())
        self._opener = build_opener(*handlers)

    def set_header(self, name: str, value: str) -> None:
        self._headers[name] = value

    def get_text(self, url: str, timeout: int = 15) -> str:
        request = Request(url, headers=self._headers, method="GET")
        with self._opener.open(request, timeout=timeout) as response:
            return response.read().decode(_charset(response.headers.get_content_charset()))

    def get_json(self, url: str, timeout: int = 15) -> Any:
        return json.loads(self.get_text(url, timeout=timeout))

    def request_json(self, method: str, url: str, payload: Any | None = None, timeout: int = 15) -> Any:
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"Accept": "application/json", **self._headers}
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = Request(url, data=data, headers=headers, method=method.upper())
        try:
            with self._opener.open(request, timeout=timeout) as response:
                csrf = response.headers.get("x-csrf-token")
                if csrf:
                    self.set_header("x-csrf-token", csrf)
                body = response.read().decode(_charset(response.headers.get_content_charset()))
                return json.loads(body) if body else None
        except HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"HTTP {exc.code} en {url}: {body[:300]}") from exc


def get_text(url: str, timeout: int = 15) -> str:
    return HttpClient().get_text(url, timeout=timeout)


def post_json(url: str, payload: Any, timeout: int = 15) -> Any:
    return HttpClient().request_json("POST", url, payload=payload, timeout=timeout)


def _charset(value: str | None) -> str:
    return value or "utf-8"


def _insecure_https_handler():
    from urllib.request import HTTPSHandler

    return HTTPSHandler(context=ssl._create_unverified_context())
