"""带访问令牌鉴权的 tdx-quant 数据源网关。

给别人连：
    set PYTHONPATH=src
    python datasource_server.py --host 0.0.0.0 --port 8000

鉴权模型：每一次请求都重新读 access_keys.json（热加载）。改完配置立即生效，
不用重启服务——这是"随时给他关掉"的核心。令牌用 accessctl.py 管理。

- HTTP  : header `X-API-Key: <token>` 或 `Authorization: Bearer <token>`
- WS    : 查询串 `?token=<token>`
- /health 探活不鉴权（不含任何行情数据）；全局 off 时连探活一起拒绝。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from urllib.parse import parse_qs

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import access_store


def _extract_token(scope: dict) -> str | None:
    headers = {k.lower(): v for k, v in scope.get("headers", [])}
    raw = headers.get(b"x-api-key")
    if raw:
        token = raw.decode("latin-1").strip()
        if token:
            return token
    auth = headers.get(b"authorization")
    if auth:
        value = auth.decode("latin-1").strip()
        if value.lower().startswith("bearer "):
            token = value[7:].strip()
            if token:
                return token
    query = parse_qs(scope.get("query_string", b"").decode("latin-1"))
    for key in ("token", "api_key"):
        if query.get(key):
            return query[key][0]
    return None


class AccessControlASGI:
    """纯 ASGI 包装：全局开关 + 每请求令牌校验，状态每次请求热加载。"""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return

        state = access_store.load()
        if not state.get("enabled", True):
            await self._reject(scope, send, 503, "service_disabled")
            return

        if scope.get("path") == "/health":
            await self.app(scope, receive, send)
            return

        token = _extract_token(scope)
        entry = access_store.find_by_token(token) if token else None
        if not entry or not entry.get("enabled", True):
            await self._reject(scope, send, 401, "unauthorized")
            return

        await self.app(scope, receive, send)

    async def _reject(self, scope, send, status: int, reason: str):
        if scope["type"] == "http":
            body = json.dumps({"ok": False, "error": reason}, ensure_ascii=False).encode()
            headers = [
                (b"content-type", b"application/json; charset=utf-8"),
                (b"content-length", str(len(body)).encode()),
            ]
            await send({"type": "http.response.start", "status": status, "headers": headers})
            await send({"type": "http.response.body", "body": body})
        else:
            await send({"type": "websocket.accept"})
            await send({"type": "websocket.close", "code": 1008, "reason": reason})


def build_app(*, host=None, hosts=None, timeout=8.0):
    from eltdx.http_server import create_app

    core = create_app(host=host, hosts=hosts, timeout=timeout)
    return AccessControlASGI(core)


def main(argv=None):
    parser = argparse.ArgumentParser(description="tdx-quant 带鉴权数据源网关")
    parser.add_argument("--host", default="0.0.0.0", help="监听地址，默认 0.0.0.0")
    parser.add_argument("--port", type=int, default=8000, help="监听端口，默认 8000")
    parser.add_argument("--tdx-host", default=None, help="通达信行情服务器地址")
    parser.add_argument("--tdx-hosts", default=None, help="多个行情服务器，逗号分隔")
    parser.add_argument("--timeout", type=float, default=8.0, help="行情请求超时秒数")
    parser.add_argument("--log-level", default="info", help="uvicorn 日志级别")
    args = parser.parse_args(argv)

    import uvicorn

    hosts = None
    if args.tdx_hosts:
        hosts = [h.strip() for h in args.tdx_hosts.split(",") if h.strip()]
    app = build_app(host=args.tdx_host, hosts=hosts, timeout=args.timeout)
    access_store.init_if_missing()
    uvicorn.run(app, host=args.host, port=args.port, log_level=args.log_level)


if __name__ == "__main__":
    main()
