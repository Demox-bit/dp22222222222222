#!/usr/bin/env python3
###Generate a local self-signed TLS certificate
from __future__ import annotations

import argparse
import ipaddress
import os
import socket
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID


def _split_hosts(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _local_ip_candidates() -> set[str]:
    candidates = {"127.0.0.1", "::1"}
    hostname = socket.gethostname()
    try:
        for family, _, _, _, sockaddr in socket.getaddrinfo(hostname, None):
            if family in {socket.AF_INET, socket.AF_INET6}:
                candidates.add(sockaddr[0])
    except socket.gaierror:
        pass
    return candidates


def _build_sans(hosts: list[str]) -> list[x509.GeneralName]:
    names: list[x509.GeneralName] = []
    seen: set[str] = set()
    for host in hosts:
        if host in seen:
            continue
        seen.add(host)
        try:
            names.append(x509.IPAddress(ipaddress.ip_address(host)))
        except ValueError:
            names.append(x509.DNSName(host))
    return names


def generate(cert_path: Path, key_path: Path, hosts: list[str], days: int, force: bool) -> None:
    if cert_path.exists() and key_path.exists() and not force:
        print(f"Using existing certificate: {cert_path}")
        return

    cert_path.parent.mkdir(parents=True, exist_ok=True)
    key_path.parent.mkdir(parents=True, exist_ok=True)

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, "XX"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Lingo Bridge Local Dev"),
            x509.NameAttribute(NameOID.COMMON_NAME, hosts[0]),
        ]
    )
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=days))
        .add_extension(x509.SubjectAlternativeName(_build_sans(hosts)), critical=False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )

    key_path.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    os.chmod(key_path, 0o600)
    print(f"Generated self-signed certificate: {cert_path}")
    print("Certificate SAN hosts:", ", ".join(hosts))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cert", default="/certs/localhost.crt")
    parser.add_argument("--key", default="/certs/localhost.key")
    parser.add_argument("--hosts", default=os.environ.get("TLS_HOSTS", "localhost,127.0.0.1"))
    parser.add_argument("--days", type=int, default=int(os.environ.get("TLS_DAYS", "365")))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    hosts = _split_hosts(args.hosts)
    hosts.extend([socket.gethostname(), "localhost"])
    hosts.extend(sorted(_local_ip_candidates()))
    if not hosts:
        hosts = ["localhost", "127.0.0.1"]
    generate(Path(args.cert), Path(args.key), hosts, args.days, args.force)


if __name__ == "__main__":
    main()
