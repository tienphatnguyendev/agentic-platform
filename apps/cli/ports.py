from __future__ import annotations

import socket

from apps.cli.constants import PortRequirement


def is_port_open(host: str, port: int, timeout: float = 0.25) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        return sock.connect_ex((host, port)) == 0


def find_occupied_ports(requirements: tuple[PortRequirement, ...]) -> list[PortRequirement]:
    return [requirement for requirement in requirements if is_port_open(requirement.host, requirement.port)]


def format_port_issue(requirement: PortRequirement) -> str:
    return (
        f"Port {requirement.host}:{requirement.port} is already in use; "
        f"{requirement.service} needs it. Please stop the process using that port and run the command again."
    )
