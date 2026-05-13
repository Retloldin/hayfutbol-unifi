from __future__ import annotations

import logging
from dataclasses import dataclass

from .aggregation import aggregate_ips, format_networks
from .config import AppConfig
from .fetcher import fetch_blocked_ips
from .notify import notify
from .state import SyncState, save_state
from .unifi import UnifiClient

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class SyncResult:
    ip_count: int
    destination_count: int
    changed: bool
    enabled: bool
    dry_run: bool
    destinations: list[str]


def sync_once(config: AppConfig, dry_run: bool = False) -> SyncResult:
    try:
        ips = fetch_blocked_ips(config.source.url, config.source.timeout_seconds)
        destinations = format_networks(aggregate_ips(ips, config.aggregation))
    except Exception as exc:
        notify(config.notifications, f"hayfutbol-unifi: fallo leyendo/agregando IPs: {exc}")
        raise

    client = UnifiClient(config.unifi)
    try:
        client.login()
        rule = client.get_rule()
        update = client.build_update(rule, destinations)
        if update.changed and not dry_run:
            client.update_rule(update.payload)
            notify(config.notifications, _change_message(len(ips), len(destinations), update.enabled))
        if not dry_run:
            save_state(config.runtime.state_file, SyncState(last_destinations=destinations))
    except Exception as exc:
        notify(config.notifications, f"hayfutbol-unifi: fallo actualizando UniFi; regla no modificada: {exc}")
        raise

    LOGGER.info(
        "sync ip_count=%s destination_count=%s changed=%s enabled=%s dry_run=%s",
        len(ips),
        len(destinations),
        update.changed,
        update.enabled,
        dry_run,
    )
    return SyncResult(
        ip_count=len(ips),
        destination_count=len(destinations),
        changed=update.changed,
        enabled=update.enabled,
        dry_run=dry_run,
        destinations=destinations,
    )


def _change_message(ip_count: int, destination_count: int, enabled: bool) -> str:
    status = "activada" if enabled else "pausada"
    return (
        "hayfutbol-unifi: regla PBR actualizada "
        f"({status}, {ip_count} IPs bloqueadas, {destination_count} destinos CIDR)"
    )
