from __future__ import annotations

import ipaddress
from collections.abc import Iterable

from .config import AggregationConfig


def aggregate_ips(
    ips: Iterable[ipaddress.IPv4Address],
    config: AggregationConfig,
) -> list[ipaddress.IPv4Network]:
    clean_ips = sorted({ip for ip in ips if _is_allowed(ip, config.exclude_private)})
    if not clean_ips:
        return []

    exact = list(ipaddress.collapse_addresses(ipaddress.ip_network(f"{ip}/32") for ip in clean_ips))
    if not config.allow_overinclude or len(exact) <= config.target_max_entries:
        return sorted(exact)

    for prefix in range(config.initial_overinclude_prefix, config.minimum_overinclude_prefix - 1, -1):
        networks = {
            ipaddress.ip_network(f"{ip}/{prefix}", strict=False)
            for ip in clean_ips
        }
        collapsed = list(ipaddress.collapse_addresses(networks))
        if len(collapsed) <= config.target_max_entries:
            return sorted(collapsed)

    widest = {
        ipaddress.ip_network(f"{ip}/{config.minimum_overinclude_prefix}", strict=False)
        for ip in clean_ips
    }
    return sorted(ipaddress.collapse_addresses(widest))


def format_networks(networks: Iterable[ipaddress.IPv4Network]) -> list[str]:
    return [str(network) for network in sorted(networks)]


def _is_allowed(ip: ipaddress.IPv4Address, exclude_private: bool) -> bool:
    if not exclude_private:
        return True
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )
