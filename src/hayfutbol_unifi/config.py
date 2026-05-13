from __future__ import annotations

from dataclasses import dataclass, field, fields
from pathlib import Path
import tomllib
from typing import Any


@dataclass(frozen=True)
class SourceConfig:
    provider: str
    endpoints: dict[str, str]
    timeout_seconds: int = 15

    @property
    def url(self) -> str:
        try:
            return self.endpoints[self.provider]
        except KeyError as exc:
            known = ", ".join(sorted(self.endpoints))
            raise ValueError(f"Proveedor desconocido '{self.provider}'. Opciones: {known}") from exc


@dataclass(frozen=True)
class AggregationConfig:
    target_max_entries: int = 250
    allow_overinclude: bool = True
    initial_overinclude_prefix: int = 29
    minimum_overinclude_prefix: int = 24
    exclude_private: bool = True


@dataclass(frozen=True)
class UnifiConfig:
    base_url: str
    username: str = ""
    password: str = ""
    api_key: str = ""
    auth_method: str = "auto"
    site: str = "default"
    verify_tls: bool = False
    rule_id: str = ""


@dataclass(frozen=True)
class RuntimeConfig:
    empty_interval_seconds: int = 300
    active_interval_seconds: int = 30
    state_file: str = "state.json"
    log_file: str = "hayfutbol-unifi.log"
    log_level: str = "INFO"


@dataclass(frozen=True)
class NotificationConfig:
    enabled: bool = False
    telegram: dict[str, Any] = field(default_factory=dict)
    discord: dict[str, Any] = field(default_factory=dict)
    slack: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AppConfig:
    source: SourceConfig
    aggregation: AggregationConfig
    unifi: UnifiConfig
    runtime: RuntimeConfig
    notifications: NotificationConfig


def load_config(path: str | Path, require_rule_id: bool = True) -> AppConfig:
    config_path = Path(path)
    with config_path.open("rb") as handle:
        raw = tomllib.load(handle)

    source_raw = raw.get("source", {})
    endpoints = source_raw.get("endpoints", {})
    provider = source_raw.get("provider")
    if not provider:
        raise ValueError("Falta source.provider en la configuracion")
    if not isinstance(endpoints, dict) or not endpoints:
        raise ValueError("Falta source.endpoints en la configuracion")
    if provider not in endpoints:
        known = ", ".join(sorted(endpoints))
        raise ValueError(f"source.provider '{provider}' no existe en source.endpoints. Opciones: {known}")

    unifi_raw = raw.get("unifi", {})
    if not unifi_raw.get("base_url"):
        raise ValueError("Falta unifi.base_url en la configuracion")
    auth_method = unifi_raw.get("auth_method", "auto")
    if auth_method == "api_key" and not unifi_raw.get("api_key"):
        raise ValueError("unifi.auth_method=api_key requiere unifi.api_key")
    if auth_method == "local" and not (unifi_raw.get("username") and unifi_raw.get("password")):
        raise ValueError("unifi.auth_method=local requiere unifi.username y unifi.password")
    if not unifi_raw.get("api_key") and not (unifi_raw.get("username") and unifi_raw.get("password")):
        raise ValueError("Configura unifi.api_key o unifi.username/unifi.password")
    if require_rule_id and not unifi_raw.get("rule_id"):
        raise ValueError("Falta unifi.rule_id en la configuracion")

    return AppConfig(
        source=SourceConfig(
            provider=provider,
            endpoints=endpoints,
            timeout_seconds=int(source_raw.get("timeout_seconds", 15)),
        ),
        aggregation=AggregationConfig(**raw.get("aggregation", {})),
        unifi=UnifiConfig(**_known_dataclass_values(UnifiConfig, unifi_raw)),
        runtime=RuntimeConfig(**raw.get("runtime", {})),
        notifications=NotificationConfig(
            enabled=raw.get("notifications", {}).get("enabled", False),
            telegram=raw.get("notifications", {}).get("telegram", {}),
            discord=raw.get("notifications", {}).get("discord", {}),
            slack=raw.get("notifications", {}).get("slack", {}),
        ),
    )


def _known_dataclass_values(cls: type, values: dict[str, Any]) -> dict[str, Any]:
    known = {item.name for item in fields(cls)}
    return {key: value for key, value in values.items() if key in known}
