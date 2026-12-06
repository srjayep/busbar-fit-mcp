"""Run the busbar fit browser demo on this computer."""

import argparse
import asyncio
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
from urllib.parse import parse_qs, urlsplit
import webbrowser

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import TextContent

from busbar_mcp.agents.supplier_deviation import run_demo as run_supplier_deviation
from busbar_mcp.engineering.fit import DEMO


ROOT = Path(__file__).resolve().parents[2]
WEB_ASSETS = Path(__file__).resolve().parent / "assets"
ASSETS = {
    "/supplier-deviation": (WEB_ASSETS / "supplier_deviation_web.html", "text/html; charset=utf-8"),
    "/supplier-deviation.js": (WEB_ASSETS / "supplier_deviation_web.js", "text/javascript; charset=utf-8"),
    "/rack-fit": (WEB_ASSETS / "rack_fit_demo.html", "text/html; charset=utf-8"),
    "/rack-connector-mating-points.webp": (ROOT / "docs/images/rack-connector-mating-points.webp", "image/webp"),
    "/fit-viewer.js": (WEB_ASSETS / "fit_viewer.js", "text/javascript; charset=utf-8"),
    "/": (WEB_ASSETS / "web_demo.html", "text/html; charset=utf-8"),
    "/fit-diagram.png": (ROOT / "docs/images/busbar-fit-5mm.png", "image/png"),
}
MCP_SERVER = StdioServerParameters(command=sys.executable, args=["-m", "busbar_mcp.mcp.server"], cwd=ROOT)


class FitToolError(Exception):
    """The MCP server rejected the fit request."""


async def call_fit_tool(change_id: str, part_number: str, tool: str = "compare_busbar_fit") -> dict:
    async with asyncio.timeout(15):
        async with stdio_client(MCP_SERVER) as (reader, writer):
            async with ClientSession(reader, writer) as session:
                await session.initialize()
                result = await session.call_tool(
                    tool, {"change_id": change_id, "part_number": part_number}
                )

    message = next((item.text for item in result.content if isinstance(item, TextContent)), None)
    if result.isError:
        raise FitToolError(message or "The MCP fit tool rejected the request.")
    report = result.structuredContent if result.structuredContent is not None else json.loads(message or "null")
    if not isinstance(report, dict):
        raise RuntimeError("The MCP fit tool did not return a JSON object.")
    return report


class DemoHandler(BaseHTTPRequestHandler):
    def respond(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, data, status=HTTPStatus.OK):
        self.respond(status, "application/json; charset=utf-8", json.dumps(data, indent=2).encode("utf-8"))

    def show_supplier_deviation(self, include_impact):
        try:
            disposition = None
            if include_impact:
                path = ROOT / "fixtures" / "sample_disposition.json"
                disposition = json.loads(path.read_text(encoding="utf-8"))
            report = asyncio.run(asyncio.wait_for(run_supplier_deviation("DEV-017", disposition), 20))
            if report["status"] == "tool_rejected_request":
                raise RuntimeError("The MCP server rejected the supplier deviation fixture.")
        except Exception as error:
            self.log_error("Supplier deviation demo failed: %s", error)
            self.send_json({"error": "The supplier deviation demo could not complete."}, HTTPStatus.BAD_GATEWAY)
            return
        self.send_json(report)

    def do_GET(self):
        request = urlsplit(self.path)
        if request.path in ASSETS:
            path, content_type = ASSETS[request.path]
            self.respond(HTTPStatus.OK, content_type, path.read_bytes())
        elif request.path in {"/api/supplier-deviation", "/api/supplier-deviation/impact"}:
            self.show_supplier_deviation(request.path.endswith("/impact"))
        elif request.path == "/api/cases":
            self.send_json([
                {"change_id": change_id, "summary": case["summary"], "part_number": case["part_number"]}
                for change_id, case in DEMO["changes"].items()
            ])
        elif request.path in {"/api/fit", "/api/scene", "/api/model"}:
            query = parse_qs(request.query, keep_blank_values=True)
            try:
                change_id, = query.get("change_id", [])
                part_number, = query.get("part_number", [])
            except ValueError:
                self.send_json({"error": "Provide one change ID and one part number."}, HTTPStatus.BAD_REQUEST)
                return
            try:
                tool = "compare_busbar_fit" if request.path == "/api/fit" else "export_busbar_fit_scene"
                report = asyncio.run(call_fit_tool(change_id, part_number, tool))
            except FitToolError as error:
                self.send_json({"error": str(error)}, HTTPStatus.BAD_REQUEST)
                return
            except Exception as error:
                self.log_error("Busbar Fit MCP request failed: %s", error)
                self.send_json({"error": "The local MCP server could not complete the fit check."}, HTTPStatus.BAD_GATEWAY)
                return
            if request.path == "/api/scene":
                self.respond(HTTPStatus.OK, "application/octet-stream", report["openusd_scene"].encode("utf-8"))
            elif request.path == "/api/model":
                self.send_json({"report": report["report"], "geometry": report["geometry"]})
            else:
                self.send_json(report)
        else:
            self.send_json({"error": "Page not found."}, HTTPStatus.NOT_FOUND)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000, help="local port (default: 8000)")
    parser.add_argument("--open", action="store_true", help="open the website in your browser")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), DemoHandler) as server:
        url = f"http://127.0.0.1:{server.server_port}"
        print(f"Busbar Fit Demo is running at {url}", flush=True)
        try:
            if args.open and not webbrowser.open(url):
                print(f"Open {url} in your browser.", flush=True)
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
