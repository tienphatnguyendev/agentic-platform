import socket

from apps.cli.constants import PortRequirement
from apps.cli.ports import find_occupied_ports, format_port_issue


def test_find_occupied_ports_detects_bound_localhost_port() -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen(1)
    port = sock.getsockname()[1]

    try:
        occupied = find_occupied_ports((PortRequirement("demo", "127.0.0.1", port),))
    finally:
        sock.close()

    assert occupied == [PortRequirement("demo", "127.0.0.1", port)]


def test_format_port_issue_names_service_and_port() -> None:
    issue = format_port_issue(PortRequirement("api", "127.0.0.1", 8000))
    assert "api" in issue
    assert "127.0.0.1:8000" in issue
    assert "stop the process" in issue
