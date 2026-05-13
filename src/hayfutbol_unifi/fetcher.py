from __future__ import annotations

import ipaddress

from .http import get_text


def fetch_blocked_ips(url: str, timeout_seconds: int = 15) -> list[ipaddress.IPv4Address]:
    return parse_ip_lines(get_text(url, timeout=timeout_seconds))


def parse_ip_lines(text: str) -> list[ipaddress.IPv4Address]:
    ips: set[ipaddress.IPv4Address] = set()
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            ip = ipaddress.ip_address(line)
        except ValueError:
            continue
        if isinstance(ip, ipaddress.IPv4Address):
            ips.add(ip)
    return sorted(ips)
