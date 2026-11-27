import asyncio
import json
import sys
import threading
from pathlib import Path
from aiohttp import web, WSMsgType


class OverlayServer:
    def __init__(self, host="127.0.0.1", port=8765):
        self.host = host
        self.port = port
        self.clients = set()
        self.messages = []
        self.max_history = 50
        self.config = {
            "fontSize": 18,
            "maxMessages": 25,
            "theme": "glass",
            "showTimestamps": False,
        }
        self._loop = None
        self._thread = None
        self._runner = None
        self._started = threading.Event()
        self._start_error = None
        base_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
        self._html_path = base_dir / "overlay.html"

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._started.clear()
        self._start_error = None
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        self._started.wait(timeout=5)
        if self._start_error:
            raise self._start_error

    def stop(self):
        if self._loop and self._loop.is_running():
            future = asyncio.run_coroutine_threadsafe(self._shutdown(), self._loop)
            try:
                future.result(timeout=3)
            except Exception:
                pass
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)

    def _run(self):
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(self._startup())
        except Exception as exc:
            self._start_error = exc
            self._started.set()
            return
        self._started.set()
        try:
            self._loop.run_forever()
        finally:
            pending = asyncio.all_tasks(self._loop)
            for task in pending:
                task.cancel()
            if pending:
                self._loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            self._loop.close()

    async def _startup(self):
        app = web.Application()
        app.router.add_get("/", self._handle_index)
        app.router.add_get("/obs", self._handle_index)
        app.router.add_get("/ws", self._handle_ws)
        app.router.add_get("/api/messages", self._handle_messages)
        self._runner = web.AppRunner(app)
        await self._runner.setup()
        site = web.TCPSite(self._runner, self.host, self.port)
        await site.start()

    async def _shutdown(self):
        for ws in list(self.clients):
            await ws.close()
        self.clients.clear()
        if self._runner:
            await self._runner.cleanup()
        if self._loop:
            self._loop.stop()

    async def _handle_index(self, request):
        content = self._html_path.read_text(encoding="utf-8")
        return web.Response(
            text=content,
            content_type="text/html",
            headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
        )

    async def _handle_messages(self, request):
        return web.json_response(
            {"messages": self.messages[-self.config["maxMessages"] :], "config": self.config},
            headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
        )

    async def _handle_ws(self, request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        self.clients.add(ws)
        try:
            await ws.send_str(
                json.dumps(
                    {
                        "type": "init",
                        "messages": self.messages[-self.config["maxMessages"] :],
                        "config": self.config,
                    },
                    ensure_ascii=False,
                )
            )
            async for msg in ws:
                if msg.type == WSMsgType.ERROR:
                    break
        finally:
            self.clients.discard(ws)
        return ws

    async def _broadcast(self, payload):
        text = json.dumps(payload, ensure_ascii=False)
        dead = []
        for ws in list(self.clients):
            try:
                await ws.send_str(text)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)

    def push_message(self, data):
        self.messages.append(data)
        if len(self.messages) > self.max_history:
            self.messages = self.messages[-self.max_history :]
        if self._loop and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(
                self._broadcast({"type": "message", "data": data}), self._loop
            )

    def update_config(self, new_config):
        self.config.update(new_config)
        if self._loop and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(
                self._broadcast({"type": "config", "data": self.config}), self._loop
            )

    def clear_messages(self):
        self.messages.clear()
        if self._loop and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(
                self._broadcast({"type": "clear"}), self._loop
            )
