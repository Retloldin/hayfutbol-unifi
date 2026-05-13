from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin

from .config import UnifiConfig
from .http import HttpClient


UNIFI_OS_LOGIN_PATH = "/api/auth/login"
TRAFFIC_ROUTES_COLLECTION_PATH = "/proxy/network/v2/api/site/{site}/trafficroutes"
TRAFFIC_ROUTE_PATH = "/proxy/network/v2/api/site/{site}/trafficroutes/{rule_id}"


@dataclass(frozen=True)
class RuleUpdate:
    changed: bool
    enabled: bool
    destinations: list[str]
    payload: dict[str, Any]


class UnifiClient:
    def __init__(self, config: UnifiConfig):
        self.config = config
        self.client = HttpClient(verify_tls=config.verify_tls)

    def login(self) -> None:
        auth_method = self._auth_method()
        if auth_method == "api_key":
            self.client.set_header("X-API-KEY", self.config.api_key)
            return
        if auth_method != "local":
            raise ValueError(f"Metodo de autenticacion UniFi no soportado: {auth_method}")
        self.client.request_json(
            "POST",
            self._url(UNIFI_OS_LOGIN_PATH),
            payload={"username": self.config.username, "password": self.config.password},
            timeout=20,
        )

    def get_rule(self) -> dict[str, Any]:
        rules = self.list_routes()
        for rule in rules:
            if rule.get("_id", rule.get("id")) == self.config.rule_id:
                return rule
        raise ValueError(f"No existe la regla trafficroutes con ID {self.config.rule_id}")

    def list_routes(self) -> list[dict[str, Any]]:
        payload = self.client.get_json(self._url(TRAFFIC_ROUTES_COLLECTION_PATH), timeout=20)
        rules = payload.get("data", payload) if isinstance(payload, dict) else payload
        if not isinstance(rules, list):
            raise ValueError("La respuesta de trafficroutes no contiene una lista de reglas")
        return [rule for rule in rules if isinstance(rule, dict)]

    def build_update(self, current_rule: dict[str, Any], destinations: list[str]) -> RuleUpdate:
        enabled = bool(destinations)
        updated = {
            **current_rule,
            "enabled": enabled,
            "matching_target": "IP",
            "domains": [],
            "regions": [],
        }
        if destinations:
            ip_addresses, ip_ranges = self._format_trafficroute_destinations(destinations)
            updated["ip_addresses"] = ip_addresses
            updated["ip_ranges"] = ip_ranges
        changed = updated != current_rule
        return RuleUpdate(changed=changed, enabled=enabled, destinations=destinations, payload=updated)

    def update_rule(self, payload: dict[str, Any]) -> None:
        self.client.request_json("PUT", self._url(TRAFFIC_ROUTE_PATH), payload=payload, timeout=30)

    def _format_trafficroute_destinations(
        self,
        destinations: list[str],
    ) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
        ip_addresses: list[dict[str, Any]] = []
        ip_ranges: list[dict[str, str]] = []

        for destination in destinations:
            network = ipaddress.ip_network(destination)
            if network.prefixlen == network.max_prefixlen:
                ip_addresses.append(
                    {
                        "ip_or_subnet": str(network),
                        "ip_version": "v4",
                        "port_ranges": [],
                        "ports": [],
                    }
                )
                continue

            ip_ranges.append(
                {
                    "ip_start": str(network.network_address),
                    "ip_stop": str(network.broadcast_address),
                    "ip_version": "v4",
                }
            )

        return ip_addresses, ip_ranges

    def _auth_method(self) -> str:
        if self.config.auth_method != "auto":
            return self.config.auth_method
        if self.config.api_key:
            return "api_key"
        return "local"

    def _url(self, path_template: str) -> str:
        path = path_template.format(site=self.config.site, rule_id=self.config.rule_id)
        return urljoin(self.config.base_url.rstrip("/") + "/", path.lstrip("/"))
