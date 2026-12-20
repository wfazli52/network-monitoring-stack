"""Load and validate the host inventory YAML."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


class ConfigError(ValueError):
    """The host inventory file is missing, unreadable or invalid."""


@dataclass(frozen=True)
class Host:
    name: str
    address: str
    group: str = "default"
    ping: bool = True
    tcp_ports: tuple[int, ...] = field(default_factory=tuple)

    def checks(self) -> list[str]:
        """Names of the checks to run, e.g. ["icmp", "tcp/22", "tcp/443"]."""
        names = ["icmp"] if self.ping else []
        names += [f"tcp/{p}" for p in self.tcp_ports]
        return names


@dataclass(frozen=True)
class Inventory:
    hosts: tuple[Host, ...]
    timeout: float = 2.0


def _port(value: Any, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 65535:
        raise ConfigError(f"{where}: TCP port must be an integer 1-65535, got {value!r}")
    return value


def parse_inventory(data: Any) -> Inventory:
    """Validate already-parsed YAML and return an Inventory."""
    if not isinstance(data, dict) or "hosts" not in data:
        raise ConfigError("inventory must be a mapping with a 'hosts' list")
    defaults = data.get("defaults") or {}
    if not isinstance(defaults, dict):
        raise ConfigError("'defaults' must be a mapping")
    timeout = defaults.get("timeout", 2.0)
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ConfigError(f"defaults.timeout must be a positive number, got {timeout!r}")
    default_ping = defaults.get("ping", True)
    default_tcp = defaults.get("tcp", [])

    raw_hosts = data["hosts"]
    if not isinstance(raw_hosts, list) or not raw_hosts:
        raise ConfigError("'hosts' must be a non-empty list")

    hosts: list[Host] = []
    seen: set[str] = set()
    for i, entry in enumerate(raw_hosts):
        where = f"hosts[{i}]"
        if not isinstance(entry, dict):
            raise ConfigError(f"{where}: each host must be a mapping")
        name = entry.get("name")
        address = entry.get("address", name)
        if not name or not isinstance(name, str):
            raise ConfigError(f"{where}: 'name' is required")
        where = f"host '{name}'"
        if name in seen:
            raise ConfigError(f"{where}: duplicate host name")
        seen.add(name)
        if not address or not isinstance(address, str):
            raise ConfigError(f"{where}: 'address' must be a hostname or IP")
        ping = entry.get("ping", default_ping)
        if not isinstance(ping, bool):
            raise ConfigError(f"{where}: 'ping' must be true or false")
        tcp = entry.get("tcp", default_tcp)
        if isinstance(tcp, int):
            tcp = [tcp]
        if not isinstance(tcp, list):
            raise ConfigError(f"{where}: 'tcp' must be a port or a list of ports")
        ports = tuple(_port(p, where) for p in tcp)
        if not ping and not ports:
            raise ConfigError(f"{where}: nothing to check (ping is off and no tcp ports)")
        hosts.append(Host(name=name, address=address, group=str(entry.get("group", "default")),
                          ping=ping, tcp_ports=ports))
    return Inventory(hosts=tuple(hosts), timeout=float(timeout))


def load_inventory(path: str | Path) -> Inventory:
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"cannot read {path}: {exc.strerror or exc}") from exc
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ConfigError(f"{path} is not valid YAML: {exc}") from exc
    return parse_inventory(data)
