from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time

from .config import load_config
from .notify import notify
from .state import load_state
from .sync import sync_once
from .unifi import UnifiClient


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="hayfutbol")
    parser.add_argument(
        "-c",
        "--config",
        default=os.environ.get("HAYFUTBOL_CONFIG", "config.toml"),
        help="Ruta del fichero TOML de configuracion.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("sync", help="Sincroniza una vez y aplica cambios si procede.")
    subparsers.add_parser("dry-run", help="Calcula y muestra que cambiaria sin modificar UniFi.")
    subparsers.add_parser("status", help="Muestra el ultimo estado local guardado.")
    subparsers.add_parser("routes", help="Lista traffic routes existentes con ID y descripcion.")
    subparsers.add_parser("export", help="Muestra el JSON de la regla UniFi configurada.")
    subparsers.add_parser("test-notify", help="Envia una notificacion de prueba.")
    subparsers.add_parser("run", help="Ejecuta el servicio continuo.")
    args = parser.parse_args(argv)

    config = load_config(args.config, require_rule_id=args.command not in {"routes", "test-notify"})
    _setup_logging(config.runtime.log_level, config.runtime.log_file)

    if args.command == "status":
        state = load_state(config.runtime.state_file)
        print(f"Destinos guardados: {len(state.last_destinations)}")
        for destination in state.last_destinations:
            print(destination)
        return 0

    if args.command in {"sync", "dry-run"}:
        result = sync_once(config, dry_run=args.command == "dry-run")
        _print_result(result)
        return 0

    if args.command == "routes":
        _print_routes(config)
        return 0

    if args.command == "export":
        _print_rule_json(config)
        return 0

    if args.command == "test-notify":
        notify(config.notifications, "hayfutbol-unifi: notificacion de prueba")
        print("Notificacion de prueba procesada. Revisa el log si no llega.")
        return 0

    if args.command == "run":
        _run_forever(config)
        return 0

    return 2


def _run_forever(config) -> None:
    while True:
        try:
            result = sync_once(config)
            interval = (
                config.runtime.active_interval_seconds
                if result.destination_count
                else config.runtime.empty_interval_seconds
            )
        except Exception:
            logging.exception("Fallo en ciclo de sincronizacion")
            interval = config.runtime.empty_interval_seconds
        time.sleep(interval)


def _print_result(result) -> None:
    print(f"IPs bloqueadas: {result.ip_count}")
    print(f"Destinos CIDR: {result.destination_count}")
    print(f"Regla activa: {'si' if result.enabled else 'no'}")
    print(f"Cambios: {'si' if result.changed else 'no'}")
    print(f"Dry-run: {'si' if result.dry_run else 'no'}")
    if result.dry_run:
        for destination in result.destinations:
            print(destination)


def _print_routes(config) -> None:
    client = UnifiClient(config.unifi)
    client.login()
    routes = client.list_routes()
    if not routes:
        print("No hay traffic routes en este site.")
        return

    rows = []
    for route in routes:
        route_id = str(route.get("_id", route.get("id", "")))
        description = str(route.get("description") or route.get("name") or route.get("comment") or "")
        enabled = "si" if route.get("enabled") else "no"
        target = str(route.get("matching_target", ""))
        rows.append((route_id, description, enabled, target))

    widths = [
        max(len("ID"), *(len(row[0]) for row in rows)),
        max(len("Descripcion"), *(len(row[1]) for row in rows)),
        max(len("Activa"), *(len(row[2]) for row in rows)),
        max(len("Destino"), *(len(row[3]) for row in rows)),
    ]
    print(f"{'ID':<{widths[0]}}  {'Descripcion':<{widths[1]}}  {'Activa':<{widths[2]}}  {'Destino':<{widths[3]}}")
    print(f"{'-' * widths[0]}  {'-' * widths[1]}  {'-' * widths[2]}  {'-' * widths[3]}")
    for route_id, description, enabled, target in rows:
        print(f"{route_id:<{widths[0]}}  {description:<{widths[1]}}  {enabled:<{widths[2]}}  {target:<{widths[3]}}")


def _print_rule_json(config) -> None:
    client = UnifiClient(config.unifi)
    client.login()
    print(json.dumps(client.get_rule(), indent=2, sort_keys=True))


def _setup_logging(level: str, log_file: str) -> None:
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        handlers=[
            logging.StreamHandler(sys.stderr),
            logging.FileHandler(log_file),
        ],
        force=True,
    )
    logging.getLogger(__name__).debug("Logging configurado con nivel %s y fichero %s", level, log_file)


if __name__ == "__main__":
    raise SystemExit(main())
