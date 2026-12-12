"""Run a real MCP initialize and tools/list against the installed distribution."""

from __future__ import annotations

import asyncio
import sys
import sysconfig
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

EXPECTED_TOOLS = {"read_notebook_page", "sync_vector_index", "export_provenance_jsonld"}


async def check_tools(work_dir: Path, expected_version: str) -> None:
    secrets = work_dir / "secrets.yml"
    secrets.write_text(
        "LABARCHIVES_AKID: fixture-akid\n"
        "LABARCHIVES_PASSWORD: fixture-password\n"
        "LABARCHIVES_REGION: http://127.0.0.1:1\n"
        "LABARCHIVES_UID: fixture-uid\n",
        encoding="utf-8",
    )
    # Run the real backend independently of the separate console-entry-point check.
    server = StdioServerParameters(
        command=sys.executable,
        args=["-I", "-c", "from labarchives_mcp.mcp_server import run; run()"],
        cwd=work_dir,
        env={
            "LABARCHIVES_CONFIG_PATH": str(secrets),
            "LABARCHIVES_STATE_DIR": str(work_dir / "state"),
        },
    )
    async with asyncio.timeout(45), stdio_client(server) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            initialized = await session.initialize()
            # Use MCP wire field names across SDK versions.
            server_info = initialized.model_dump(by_alias=True)["serverInfo"]
            assert server_info["version"] == expected_version
            listed_tools = await session.list_tools()
            tools = {tool.name: tool.model_dump(by_alias=True) for tool in listed_tools.tools}
            assert EXPECTED_TOOLS <= tools.keys(), EXPECTED_TOOLS - tools.keys()
            for name in EXPECTED_TOOLS:
                assert tools[name]["inputSchema"].get("type") == "object", name
                assert tools[name]["outputSchema"], f"Missing output schema for {name}"


def main(expected_version: str) -> None:
    import labarchives_mcp

    package_path = Path(labarchives_mcp.__file__).resolve()
    installed_path = Path(sysconfig.get_path("purelib")).resolve()
    assert package_path.is_relative_to(installed_path), f"Imported package from {package_path}"
    assert version("labarchives-mcp-pol") == expected_version
    with TemporaryDirectory(prefix="jors-mcp-") as directory:
        asyncio.run(check_tools(Path(directory), expected_version))


if __name__ == "__main__":
    main(sys.argv[1])
