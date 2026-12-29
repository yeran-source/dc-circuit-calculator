"""本地网页版直流电路计算器。

启动后在浏览器打开 http://127.0.0.1:8765
仅使用 Python 标准库，无需安装第三方包。
"""

from __future__ import annotations

import json
import sys
import threading
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from examples import EXAMPLES
from solver.circuit import Circuit, CircuitError
from solver.layout import build_layout
from solver.mesh import solve_mesh
from solver.nodal import solve_nodal
from solver.verify import kcl_residuals

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
HOST = "127.0.0.1"
PORT = 8765


def solve_payload(payload: dict) -> dict:
    elements = payload.get("elements") or []
    method = (payload.get("method") or "both").lower()
    layout_hint = payload.get("layout")
    circuit = Circuit.from_dicts(elements)
    result = {
        "ok": True,
        "layout": build_layout(circuit, layout_hint),
        "convention": {
            "ground": "参考节点为 0，电位 0 V。",
            "resistor": "电阻电流正方向：从节点 n1 流向节点 n2。",
            "voltage": "电压源 n1 为正极、n2 为负极；电流正方向也取 n1 → n2。若电流为负，表示电流实际从负极流向正极，电压源向外供电。",
            "current": "电流源电流正方向：从节点 n1 流向节点 n2。",
        },
    }
    if method in {"nodal", "both"}:
        nodal = solve_nodal(circuit)
        nodal["kcl_check"] = kcl_residuals(circuit, nodal["currents"])
        result["nodal"] = nodal
    if method in {"mesh", "both"}:
        mesh = solve_mesh(circuit)
        mesh["kcl_check"] = kcl_residuals(circuit, mesh["currents"])
        result["mesh"] = mesh
    if method not in {"nodal", "mesh", "both"}:
        raise CircuitError("分析方法只能是 nodal、mesh 或 both。")
    return result


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC), **kwargs)

    def log_message(self, format, *args):
        sys.stdout.write("[http] " + (format % args) + "\n")

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/examples":
            self._json(200, {"ok": True, "examples": EXAMPLES})
            return
        if parsed.path == "/api/health":
            self._json(200, {"ok": True})
            return
        if parsed.path == "/":
            self.path = "/index.html"
        return super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path != "/api/solve":
            self._json(404, {"ok": False, "error": "未找到接口"})
            return
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
            data = solve_payload(payload)
            self._json(200, data)
        except CircuitError as exc:
            self._json(400, {"ok": False, "error": str(exc)})
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            self._json(400, {"ok": False, "error": f"输入格式有误：{exc}"})
        except Exception as exc:  # 防止界面只看到空白失败
            self._json(500, {"ok": False, "error": f"求解失败：{exc}"})

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    open_browser = "--no-browser" not in sys.argv
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    url = f"http://{HOST}:{PORT}/"
    print("直流电路计算器已启动")
    print(f"请在浏览器中打开：{url}")
    print("关闭本窗口即可停止服务。")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
