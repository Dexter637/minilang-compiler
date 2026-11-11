"""Loopback-only HTTP bridge and static server for the MiniLang workbench."""
from __future__ import annotations

import argparse
import base64
from dataclasses import fields, is_dataclass
import json
import logging
import mimetypes
from pathlib import Path, PurePosixPath
import sys
import sysconfig
from threading import Timer
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit
import webbrowser

from . import compile_source
from .bytecode import serialize
from .cfg import format_ir
from .vm import execute

LOGGER = logging.getLogger("minilang.web")
MAX_REQUEST_BYTES = 2 * 1024 * 1024
STATIC_ROOT = Path(__file__).with_name("web_static")
EXAMPLE_FILES = (
    ("factorial", "递归阶乘", "factorial.ml"),
    ("control_flow", "条件与循环", "control_flow.ml"),
)


class RequestError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code


def _examples_root() -> Path:
    source_tree = Path(__file__).resolve().parent.parent / "examples"
    if source_tree.is_dir():
        return source_tree
    return Path(sysconfig.get_path("data")) / "share" / "minilang" / "examples"


def _diagnostic_dto(diagnostic) -> dict:
    span = None
    if diagnostic.span is not None:
        span = {field.name: getattr(diagnostic.span, field.name) for field in fields(diagnostic.span)}
    return {
        "severity": diagnostic.severity,
        "code": diagnostic.code,
        "message": diagnostic.message,
        "filename": diagnostic.filename or "<playground>",
        "span": span,
    }


def _ast_text(ast) -> str:
    """Render the existing AST model as readable indentation-only text."""
    if ast is None:
        return ""
    lines: list[str] = []

    def render(value, depth: int, label: str | None = None):
        prefix = " " * depth
        if is_dataclass(value):
            scalar_fields = []
            child_fields = []
            for item in fields(value):
                if item.name == "span":
                    continue
                child = getattr(value, item.name)
                if is_dataclass(child) or isinstance(child, tuple):
                    child_fields.append((item.name, child))
                else:
                    scalar_fields.append(f"{item.name}={child!r}")
            title = type(value).__name__
            if scalar_fields:
                title += "(" + ", ".join(scalar_fields) + ")"
            if label:
                title = f"{label}: {title}"
            lines.append(prefix + title)
            for name, child in child_fields:
                lines.append(" " * (depth + 2) + name + ":")
                if isinstance(child, tuple):
                    if not child:
                        lines.append(" " * (depth + 4) + "(empty)")
                    for entry in child:
                        render(entry, depth + 4)
                else:
                    render(child, depth + 4)
        else:
            lines.append(prefix + (f"{label}: " if label else "") + repr(value))

    render(ast, 0)
    return "\n".join(lines)


def _bytecode_dump(program) -> str:
    lines = []
    for index, function in enumerate(program.functions):
        params = ", ".join(type_.value for type_ in function.param_types) or "(none)"
        slots = ", ".join(f"{slot}: {type_.value}" for slot, type_ in enumerate(function.local_slot_types)) or "(none)"
        lines.extend((
            f"function {index} {function.name}",
            f"  return_type: {function.return_type.value}",
            f"  parameters: {params}",
            f"  local_slots: {slots}",
            f"  max_operand_stack: {function.max_operand_stack}",
            f"  code: {function.code.hex(' ')}",
        ))
    return "\n".join(lines)


def _compile_dto(source: str, optimize: bool) -> tuple[object, dict]:
    result = compile_source(source, filename="<playground>", optimize=optimize)
    diagnostics = [_diagnostic_dto(item) for item in result.diagnostics]
    if result.diagnostics or result.bytecode is None:
        return result, {"ok": False, "diagnostics": diagnostics, "artifacts": None}
    artifact = {
        "ast_text": _ast_text(result.ast),
        "ir_text": result.ir_text if result.ir_text is not None else format_ir(result.ir),
        "bytecode_dump": _bytecode_dump(result.bytecode),
        "bytecode_base64": base64.b64encode(serialize(result.bytecode)).decode("ascii"),
    }
    return result, {"ok": True, "diagnostics": diagnostics, "artifacts": artifact}


def _run_dto(source: str, optimize: bool) -> dict:
    compiled, dto = _compile_dto(source, optimize)
    if not dto["ok"]:
        return {
            "compile_ok": False,
            "diagnostics": dto["diagnostics"],
            "output": "",
            "exit_code": None,
            "runtime_diagnostic": None,
        }
    run_result = execute(compiled.bytecode)
    runtime = run_result.runtime_diagnostic
    runtime_dto = None if runtime is None else {
        "code": runtime.code,
        "message": runtime.message,
        "function": runtime.function,
        "offset": runtime.offset,
        "source_location": runtime.source_location,
        "source_location_available": runtime.source_location_available,
    }
    return {
        "compile_ok": True,
        "diagnostics": [],
        "output": run_result.output,
        "exit_code": run_result.exit_code,
        "runtime_diagnostic": runtime_dto,
    }


def _examples_dto() -> dict:
    root = _examples_root()
    examples = []
    for example_id, title, filename in EXAMPLE_FILES:
        source = (root / filename).read_text(encoding="utf-8")
        examples.append({"id": example_id, "title": title, "filename": filename, "source": source})
    return {"examples": examples}


class LoopbackHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def make_handler(*, api_only: bool = False):
    class WorkbenchHandler(BaseHTTPRequestHandler):
        server_version = "MiniLangWorkbench/1.0"

        def _send_json(self, status: int, data: dict):
            raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(raw)

        def _error(self, status: int, code: str, message: str):
            self._send_json(status, {"error": {"code": code, "message": message}})

        def _read_request(self) -> dict:
            raw_length = self.headers.get("Content-Length")
            try:
                length = int(raw_length) if raw_length is not None else -1
            except ValueError as error:
                raise RequestError(400, "E_BAD_REQUEST", "invalid Content-Length") from error
            if length < 0:
                raise RequestError(400, "E_BAD_REQUEST", "Content-Length is required")
            if length > MAX_REQUEST_BYTES:
                raise RequestError(413, "E_REQUEST_TOO_LARGE", "request body exceeds 2 MiB")
            try:
                raw = self.rfile.read(length)
            except OSError as error:
                raise RequestError(400, "E_BAD_REQUEST", "could not read request body") from error
            content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            if content_type != "application/json":
                raise RequestError(400, "E_CONTENT_TYPE", "Content-Type must be application/json")
            try:
                payload = json.loads(raw.decode("utf-8", "strict"))
            except (UnicodeDecodeError, json.JSONDecodeError) as error:
                raise RequestError(400, "E_BAD_REQUEST", "request body must be valid UTF-8 JSON") from error
            if not isinstance(payload, dict):
                raise RequestError(400, "E_BAD_REQUEST", "request body must be a JSON object")
            if set(payload) != {"source", "optimize"}:
                raise RequestError(400, "E_BAD_REQUEST", "expected source and optimize fields")
            if not isinstance(payload["source"], str) or type(payload["optimize"]) is not bool:
                raise RequestError(400, "E_BAD_REQUEST", "source must be a string and optimize must be a boolean")
            try:
                source_bytes = payload["source"].encode("utf-8", "strict")
            except UnicodeEncodeError as error:
                raise RequestError(400, "E_BAD_REQUEST", "source must contain valid Unicode scalar values") from error
            if len(source_bytes) > MAX_REQUEST_BYTES:
                raise RequestError(413, "E_REQUEST_TOO_LARGE", "source exceeds 2 MiB")
            return payload

        def _serve_static(self, raw_path: str):
            if api_only:
                self._error(404, "E_NOT_FOUND", "not found")
                return
            path = unquote(urlsplit(raw_path).path)
            if "\\" in path or "\x00" in path:
                self._error(404, "E_NOT_FOUND", "not found")
                return
            relative = PurePosixPath(path.lstrip("/"))
            if any(part in (".", "..") for part in relative.parts):
                self._error(404, "E_NOT_FOUND", "not found")
                return
            target = (STATIC_ROOT / ("index.html" if path in ("", "/") else str(relative))).resolve()
            try:
                target.relative_to(STATIC_ROOT.resolve())
            except ValueError:
                self._error(404, "E_NOT_FOUND", "not found")
                return
            if not target.is_file():
                self._error(404, "E_NOT_FOUND", "not found")
                return
            try:
                body = target.read_bytes()
            except OSError:
                LOGGER.exception("could not read workbench asset %s", target.name)
                self._error(500, "E_INTERNAL", "internal server error")
                return
            content_type, _ = mimetypes.guess_type(target.name)
            if content_type is None:
                content_type = "application/octet-stream"
            if content_type.startswith(("text/", "application/javascript")) or content_type == "image/svg+xml":
                content_type += "; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/api/health":
                self._send_json(200, {"ok": True, "service": "minilang"})
            elif path == "/api/examples":
                try:
                    self._send_json(200, _examples_dto())
                except OSError:
                    LOGGER.exception("could not read allowlisted MiniLang examples")
                    self._error(500, "E_INTERNAL", "internal server error")
            elif path.startswith("/api/"):
                self._error(404, "E_NOT_FOUND", "unknown API path")
            else:
                self._serve_static(self.path)

        def do_POST(self):
            path = urlsplit(self.path).path
            if path not in ("/api/compile", "/api/run"):
                self._error(404, "E_NOT_FOUND", "unknown API path")
                return
            try:
                payload = self._read_request()
                if path == "/api/compile":
                    _, dto = _compile_dto(payload["source"], payload["optimize"])
                else:
                    dto = _run_dto(payload["source"], payload["optimize"])
                self._send_json(200, dto)
            except RequestError as error:
                self._error(error.status, error.code, str(error))
            except Exception:
                LOGGER.exception("MiniLang workbench request failed")
                self._error(500, "E_INTERNAL", "internal server error")

        def log_message(self, fmt: str, *args):
            LOGGER.info("%s - %s", self.address_string(), fmt % args)

    return WorkbenchHandler


def serve(*, port: int = 8765, api_only: bool = False, open_browser: bool = False):
    if not 0 <= port <= 65535:
        raise SystemExit("端口必须在 0 到 65535 之间。")
    if not api_only and not (STATIC_ROOT / "index.html").is_file():
        raise SystemExit("MiniLang 工作台静态文件不存在；请先在 web/ 目录运行 npm ci 和 npm run build。")
    try:
        server = LoopbackHTTPServer(("127.0.0.1", port), make_handler(api_only=api_only))
    except OSError as error:
        raise SystemExit(f"无法在 127.0.0.1:{port} 启动 MiniLang 服务：{error}") from error
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"MiniLang workbench: {url}", flush=True)
    if open_browser:
        Timer(0.25, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("MiniLang workbench stopped.", flush=True)
    finally:
        server.server_close()


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m minilang.web")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--api-only", action="store_true")
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("--port must be between 0 and 65535")
    serve(port=args.port, api_only=args.api_only, open_browser=not args.api_only)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
