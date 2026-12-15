"""Build a host-specific development plugin without embedding keys or recordings."""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from .device import https


def package(out: Path, resource: str, authorization: str, token: str, client: str):
    for url in (resource, authorization, token):
        if "?" in https(url):
            raise ValueError("No credentials or query parameters in plugin URLs")
    if not resource.endswith("/mcp") or not client.strip():
        raise ValueError("Provide the public /mcp resource and registered client ID")
    manifest = {
        "name": "baktune",
        "version": "0.1.0",
        "description": "Review timing with a paired BakTune Mac. Only the musician approves and exports.",
    }
    auth = {
        "type": "oauth",
        "authorizationUrl": authorization,
        "tokenUrl": token,
        "client": {"mode": "provided", "clientId": client},
        "baseScopes": ["agent"],
    }
    server = {
        "type": "streamable-http",
        "url": resource,
        "extensions": {"com.openai": {"auth": auth}},
    }
    schemas = "https://agent-plugins.org/schemas/1.0.0/"
    files = {
        "plugin.json": {"$schema": schemas + "plugin.schema.json", **manifest},
        "mcp.json": {
            "$schema": schemas + "mcp.schema.json",
            "mcpServers": {"baktune": server},
        },
    }
    with ZipFile(out, "x") as archive:
        for name, data in files.items():
            archive.writestr(name, json.dumps(data, indent=2))
        archive.write(Path(__file__).with_name("SKILL.md"), "skills/baktune/SKILL.md")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("resource")
    cli.add_argument("authorization_url")
    cli.add_argument("token_url")
    cli.add_argument("client_id")
    args = cli.parse_args()
    package(
        args.output,
        args.resource,
        args.authorization_url,
        args.token_url,
        args.client_id,
    )
