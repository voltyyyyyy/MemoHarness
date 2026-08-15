#!/usr/bin/env python3
"""API logging proxy — captures every LLM request/response incl. reasoning traces.

Exposes OpenAI-compatible endpoints (/v1/chat/completions, /v1/responses,
/v1/models, /v1/embeddings) and Anthropic-compatible (/v1/messages), forwards
to the configured upstream, and logs every exchange to <log-dir>/<setup>.jsonl.

/v1/responses is translated to the upstream's /v1/chat/completions (and back),
because Codex CLIs speak the Responses API while NVIDIA/OpenRouter serve Chat
Completions. Both HTTP/SSE and WebSocket transports are supported (Codex picks
either depending on version/environment); raw upstream chunks (incl.
`reasoning_content`) are tee'd to <log-dir>/<setup>.raw/<ts>.sse.

Usage:
  python api_log_proxy.py --port 8088 --setup setup-1 \
      --openai-target https://integrate.api.nvidia.com/v1 \
      --anthropic-target https://integrate.api.nvidia.com/anthropic \
      --log-dir logs/api
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import http.client
import json
import socket
import ssl
import struct
import threading
import time
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

LOG_LOCK = threading.Lock()
WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


class TokenBucket:
    """Rate limiter for upstream requests (NVIDIA keys are ~40 RPM).

    Bursts get queued here instead of 429ing: codex clients retry 429s
    aggressively, and each retry burns another RPM slot, which saturates
    the limit and starves the agent (observed: super agents burst-firing).
    """

    def __init__(self, rate_per_min: float = 30.0, burst: int = 10) -> None:
        self.rate = rate_per_min / 60.0
        self.burst = float(burst)
        self.tokens = self.burst
        self.lock = threading.Lock()
        self.last = time.monotonic()

    def acquire(self, timeout: float = 45.0) -> bool:
        deadline = time.monotonic() + timeout
        while True:
            with self.lock:
                now = time.monotonic()
                self.tokens = min(self.burst, self.tokens + (now - self.last) * self.rate)
                self.last = now
                if self.tokens >= 1.0:
                    self.tokens -= 1.0
                    return True
            if time.monotonic() >= deadline:
                return False  # fail-open: let it through rather than drop the call
            time.sleep(0.2)


UPSTREAM_BUCKET = TokenBucket(rate_per_min=25.0, burst=5)  # overridden in main() via --rate-limit


def ts_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def open_conn(target: str) -> tuple[str, str, int, http.client.HTTPConnection | http.client.HTTPSConnection]:
    parts = urlsplit(target)
    scheme = parts.scheme or "https"
    host = parts.hostname
    port = parts.port or (443 if scheme == "https" else 80)
    conn_cls = http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection
    conn = conn_cls(host, port, timeout=900,
                    context=(ssl.create_default_context() if scheme == "https" else None))
    return scheme, host, port, conn


def forward(method: str, path: str, body: bytes, target: str, headers: dict) -> tuple[int, bytes, dict]:
    UPSTREAM_BUCKET.acquire()
    _, host, port, conn = open_conn(target)
    fwd_headers = {k: v for k, v in headers.items() if k.lower() not in ("host", "content-length", "accept-encoding")}
    fwd_headers["Content-Length"] = str(len(body))
    fwd_headers["Accept-Encoding"] = "identity"
    conn.request(method, path, body=body, headers=fwd_headers)
    resp = conn.getresponse()
    data = resp.read()
    out_headers = {k: v for k, v in resp.getheaders()}
    conn.close()
    return resp.status, data, out_headers


# ---------------------------------------------------------------------------
# WebSocket framing (RFC 6455, client side only)
# ---------------------------------------------------------------------------

def ws_accept_key(key: str) -> str:
    return base64.b64encode(hashlib.sha1((key + WS_GUID).encode()).digest()).decode()


def ws_read_frame(sock: socket.socket) -> tuple[int, bytes]:
    hdr = b""
    while len(hdr) < 2:
        chunk = sock.recv(2 - len(hdr))
        if not chunk:
            raise ConnectionError("ws closed during header")
        hdr += chunk
    opcode = hdr[0] & 0x0F
    masked = hdr[1] & 0x80
    length = hdr[1] & 0x7F
    if length == 126:
        length = struct.unpack(">H", _recv_exact(sock, 2))[0]
    elif length == 127:
        length = struct.unpack(">Q", _recv_exact(sock, 8))[0]
    mask = _recv_exact(sock, 4) if masked else b""
    payload = _recv_exact(sock, length)
    if masked:
        payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    return opcode, payload


def _recv_exact(sock: socket.socket, n: int) -> bytes:
    data = b""
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if not chunk:
            raise ConnectionError("ws closed mid-frame")
        data += chunk
    return data


def ws_send_frame(sock: socket.socket, opcode: int, payload: bytes) -> None:
    hdr = bytes([0x80 | opcode])
    n = len(payload)
    if n < 126:
        hdr += bytes([n])
    elif n < 65536:
        hdr += bytes([126]) + struct.pack(">H", n)
    else:
        hdr += bytes([127]) + struct.pack(">Q", n)
    sock.sendall(hdr + payload)


def ws_close(sock: socket.socket) -> None:
    try:
        ws_send_frame(sock, 0x8, struct.pack(">H", 1000))
        sock.sendall(b"")
    except OSError:
        pass


def ws_handle_incoming(sock: socket.socket, select_imported: bool = True) -> bool:
    """Non-blocking: answer pings, react to close. Returns False when peer closed."""
    import select

    try:
        readable, _, _ = select.select([sock], [], [], 0.0)
        if not readable:
            return True
        opcode, payload = ws_read_frame(sock)
        if opcode == 0x9:  # ping -> pong
            ws_send_frame(sock, 0xA, payload)
        elif opcode == 0x8:  # close
            return False
        return True
    except (ConnectionError, OSError):
        return False


# ---------------------------------------------------------------------------
# Responses API <-> Chat Completions translation
# ---------------------------------------------------------------------------

def _input_item_to_message(item) -> dict | None:
    if isinstance(item, str):
        return {"role": "user", "content": item}
    if not isinstance(item, dict):
        return None
    itype = item.get("type")
    if itype == "message" or "role" in item:
        role = item.get("role", "user")
        content = item.get("content")
        if isinstance(content, list):
            content = "".join((p.get("text", "") if isinstance(p, dict) else str(p)) for p in content)
        return {"role": role, "content": content or ""}
    if itype == "function_call":
        return {
            "role": "assistant", "content": None,
            "tool_calls": [{
                "id": item.get("call_id") or item.get("id") or f"fc_{uuid.uuid4().hex[:16]}",
                "type": "function",
                "function": {"name": item.get("name", ""), "arguments": item.get("arguments", "{}")},
            }],
        }
    if itype == "function_call_output":
        return {"role": "tool", "tool_call_id": item.get("call_id") or "", "content": item.get("output", "")}
    return None


def responses_to_chat(req: dict) -> dict:
    messages = []
    if req.get("instructions"):
        messages.append({"role": "system", "content": req["instructions"]})
    for item in req.get("input") or []:
        msg = _input_item_to_message(item)
        if msg:
            messages.append(msg)
    chat: dict = {"model": req.get("model"), "messages": messages}
    tools = []
    for t in req.get("tools") or []:
        if isinstance(t, dict) and t.get("type") == "function":
            tools.append({"type": "function", "function": {
                "name": t.get("name"), "description": t.get("description", ""),
                "parameters": t.get("parameters", {})}})
    if tools:
        chat["tools"] = tools
    if req.get("tool_choice"):
        chat["tool_choice"] = req["tool_choice"]
    for k in ("temperature", "top_p"):
        if req.get(k) is not None:
            chat[k] = req[k]
    if req.get("max_output_tokens"):
        chat["max_tokens"] = req["max_output_tokens"]
    chat["stream"] = bool(req.get("stream"))
    return chat


def _output_from_choice(choice: dict) -> list[dict]:
    outputs = []
    msg = choice.get("message") or {}
    if msg.get("content"):
        outputs.append({"type": "message", "id": f"msg_{uuid.uuid4().hex[:16]}",
                        "role": "assistant", "status": "completed",
                        "content": [{"type": "output_text", "text": msg["content"], "annotations": []}]})
    for tc in msg.get("tool_calls") or []:
        fn = tc.get("function") or {}
        cid = tc.get("id") or f"fc_{uuid.uuid4().hex[:16]}"
        outputs.append({"type": "function_call", "id": cid, "call_id": cid,
                        "name": fn.get("name", ""), "arguments": fn.get("arguments", "{}"),
                        "status": "completed"})
    return outputs


def chat_to_responses(chat_resp: dict, model: str | None) -> dict:
    usage = chat_resp.get("usage") or {}
    outputs: list[dict] = []
    for choice in chat_resp.get("choices") or []:
        outputs.extend(_output_from_choice(choice))
    if not outputs:
        outputs.append({"type": "message", "id": f"msg_{uuid.uuid4().hex[:16]}",
                        "role": "assistant", "status": "completed",
                        "content": [{"type": "output_text", "text": "", "annotations": []}]})
    return {
        "id": f"resp_{uuid.uuid4().hex[:16]}", "object": "response",
        "created_at": int(time.time()), "status": "completed",
        "model": model or chat_resp.get("model"), "output": outputs,
        "usage": {"input_tokens": usage.get("prompt_tokens", 0),
                  "output_tokens": usage.get("completion_tokens", 0),
                  "total_tokens": usage.get("total_tokens", 0)},
    }


def sse(data: dict) -> bytes:
    etype = data.get("type", "response.done")
    return (f"event: {etype}\n"
            f"data: {json.dumps(data, ensure_ascii=False)}\n\n").encode("utf-8")


class StreamTranslator:
    """Incremental Responses-API event translator fed by chat-completions chunks."""

    def __init__(self, req_model: str | None) -> None:
        self.rid = f"resp_{uuid.uuid4().hex[:16]}"
        self.mid = f"msg_{uuid.uuid4().hex[:16]}"
        self.created = int(time.time())
        self.model = req_model
        self.content: list[str] = []
        self.content_started = False
        self.tools: dict[int, dict] = {}
        self.finish: str | None = None
        self.usage: dict = {}
        self._done_emitted = False

    def _base(self, status: str) -> dict:
        return {"id": self.rid, "object": "response", "created_at": self.created,
                "status": status, "model": self.model, "output": []}

    def begin(self) -> bytes:
        return sse({"type": "response.created", "response": self._base("in_progress")}) + \
               sse({"type": "response.in_progress", "response": self._base("in_progress")})

    def feed(self, payload: dict) -> bytes:
        out = bytearray()
        choice = (payload.get("choices") or [{}])[0]
        delta = choice.get("delta") or {}
        if choice.get("finish_reason"):
            self.finish = choice["finish_reason"]
        if payload.get("usage"):
            self.usage = payload["usage"]
        elif delta.get("usage"):
            self.usage = delta["usage"]
        if delta.get("content"):
            if not self.content_started:
                self.content_started = True
                out += sse({"type": "response.output_item.added",
                            "item": {"type": "message", "id": self.mid, "status": "in_progress",
                                     "role": "assistant", "content": []}})
                out += sse({"type": "response.content_part.added",
                            "item_id": self.mid, "output_index": 0, "content_index": 0,
                            "part": {"type": "output_text", "text": "", "annotations": []}})
            self.content.append(delta["content"])
            out += sse({"type": "response.output_text.delta",
                        "item_id": self.mid, "output_index": 0, "content_index": 0,
                        "delta": delta["content"]})
        for tc in delta.get("tool_calls") or []:
            idx = tc.get("index", 0)
            slot = self.tools.setdefault(idx, {"id": tc.get("id") or f"fc_{uuid.uuid4().hex[:16]}",
                                               "name": "", "arguments": ""})
            fn = tc.get("function") or {}
            if fn.get("name"):
                slot["name"] += fn["name"]
            if fn.get("arguments"):
                out += sse({"type": "response.custom_tool_call_input.delta",
                            "item_id": slot["id"], "call_id": slot["id"], "output_index": idx,
                            "delta": fn.get("arguments", "")})
                slot["arguments"] += fn["arguments"]
        return bytes(out)

    def finish_events(self) -> bytes:
        out = bytearray()
        if self.content_started:
            text = "".join(self.content)
            out += sse({"type": "response.output_text.done", "item_id": self.mid, "output_index": 0,
                        "content_index": 0, "text": text})
            out += sse({"type": "response.content_part.done", "item_id": self.mid, "output_index": 0,
                        "content_index": 0,
                        "part": {"type": "output_text", "text": text, "annotations": []}})
            out += sse({"type": "response.output_item.done",
                        "item": {"type": "message", "id": self.mid, "status": "completed",
                                 "role": "assistant",
                                 "content": [{"type": "output_text", "text": text, "annotations": []}]}})
        for idx, slot in self.tools.items():
            out += sse({"type": "response.output_item.added",
                        "item": {"type": "function_call", "id": slot["id"], "call_id": slot["id"],
                                 "name": slot["name"], "arguments": "", "status": "in_progress"}})
            out += sse({"type": "response.output_item.done",
                        "item": {"type": "function_call", "id": slot["id"], "call_id": slot["id"],
                                 "name": slot["name"], "arguments": slot["arguments"], "status": "completed"}})
        return bytes(out)

    def completed(self) -> bytes:
        if self._done_emitted:
            return b""
        self._done_emitted = True
        usage = self.usage or {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
        final = self._base("completed")
        final["usage"] = {"input_tokens": usage.get("prompt_tokens", 0),
                          "output_tokens": usage.get("completion_tokens", 0),
                          "total_tokens": usage.get("total_tokens", 0)}
        return sse({"type": "response.completed", "response": final}) + \
               sse({"type": "response.done", "response": final}) + \
               b"data: [DONE]\n\n"


def split_sse_events(buf: bytes) -> list[bytes]:
    """Split a concatenated SSE buffer into individual 'event:/data:' blocks."""
    events = []
    for block in buf.split(b"\n\n"):
        block = block.strip(b"\n")
        if block:
            events.append(block + b"\n\n")
    return events


# ---------------------------------------------------------------------------
# Proxy handler
# ---------------------------------------------------------------------------

class ProxyHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _log(self, entry: dict) -> None:
        entry["ts"] = ts_iso()
        entry["setup"] = self.server.setup_name
        with LOG_LOCK:
            with open(self.server.log_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def _route(self, method: str, path: str) -> None:
        self._t0 = time.time()
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""

        route = path.rstrip("/")
        upgrade = (self.headers.get("Upgrade") or "").lower() == "websocket"
        if route == "/v1/responses" and upgrade:
            self._translate_responses_ws()
            return
        if route == "/v1/chat/completions":
            self._passthrough(method, "/v1/chat/completions", body)
        elif route == "/v1/responses":
            self._translate_responses(body)
        elif route == "/v1/messages":
            self._passthrough(method, path, body, anthropic=True)
        elif route in ("/v1/models", "/v1/embeddings"):
            self._passthrough(method, route, body)
        else:
            self.send_error(404, f"not proxied: {path}")

    def _passthrough(self, method: str, fwd_path: str, body: bytes, anthropic: bool = False) -> None:
        target = self.server.anthropic_target if anthropic else self.server.openai_target
        try:
            req_payload = json.loads(body.decode("utf-8", errors="replace")) if body else {}
        except json.JSONDecodeError:
            req_payload = {"_raw": body.decode("utf-8", errors="replace")[:2000]}
        try:
            status, resp_body, resp_headers = forward(method, fwd_path, body, target, dict(self.headers))
        except Exception as exc:
            self._log({"event": "forward_error", "path": fwd_path, "error": str(exc)})
            self.send_error(502, f"upstream error: {exc}")
            return
        try:
            resp_payload = json.loads(resp_body.decode("utf-8", errors="replace")) if resp_body else {}
        except json.JSONDecodeError:
            resp_payload = {"_raw": resp_body.decode("utf-8", errors="replace")[:2000]}
        self._log({"event": "exchange", "method": method, "path": fwd_path, "status": status,
                   "latency_ms": round((time.time() - self._t0) * 1000),
                   "model": (req_payload or {}).get("model"),
                   "req": req_payload, "resp": resp_payload})
        self.send_response(status)
        for k, v in resp_headers.items():
            if k.lower() not in ("transfer-encoding", "connection", "content-length"):
                self.send_header(k, v)
        self.send_header("Content-Length", str(len(resp_body)))
        self.end_headers()
        self.wfile.write(resp_body)

    # ---- shared upstream streaming used by both HTTP-SSE and WS transports ----
    def _upstream_stream(self, chat_req: dict) -> tuple[object, dict]:
        UPSTREAM_BUCKET.acquire()
        _, host, port, conn = open_conn(self.server.openai_target)
        fwd_headers = {k: v for k, v in self.headers.items()
                       if k.lower() not in ("host", "content-length", "accept-encoding", "accept", "upgrade", "connection", "sec-websocket-key", "sec-websocket-version", "sec-websocket-extensions")}
        fwd_headers["Content-Length"] = str(len(json.dumps(chat_req).encode()))
        fwd_headers["Accept-Encoding"] = "identity"
        fwd_headers["Accept"] = "text/event-stream"
        conn.request("POST", "/v1/chat/completions", body=json.dumps(chat_req).encode(), headers=fwd_headers)
        resp = conn.getresponse()
        if resp.status >= 400:
            err_body = resp.read()
            conn.close()
            return None, {"status": resp.status, "body": err_body}
        return resp, {"status": resp.status, "body": b""}

    def _translate_responses(self, body: bytes) -> None:
        req_payload = json.loads(body.decode("utf-8", errors="replace")) if body else {}
        chat_req = responses_to_chat(req_payload)
        stream = bool(req_payload.get("stream"))
        entry = {"event": "exchange", "method": "POST", "path": "/v1/responses",
                 "model": req_payload.get("model"), "req": req_payload,
                 "transport": "http_sse" if stream else "http_json"}

        if not stream:
            try:
                status, resp_body, _ = forward("POST", "/v1/chat/completions",
                                               json.dumps(chat_req).encode(),
                                               self.server.openai_target, dict(self.headers))
            except Exception as exc:
                entry.update({"event": "forward_error", "error": str(exc)})
                self._log(entry)
                self.send_error(502, f"upstream error: {exc}")
                return
            try:
                chat_resp = json.loads(resp_body.decode("utf-8", errors="replace"))
            except json.JSONDecodeError:
                chat_resp = {}
            if status >= 400:
                resp_payload = chat_resp
                entry.update({"status": status,
                              "latency_ms": round((time.time() - self._t0) * 1000),
                              "resp": resp_payload, "upstream_chat_req": chat_req,
                              "upstream_chat_resp": chat_resp})
                self._log(entry)
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(resp_body)))
                self.end_headers()
                self.wfile.write(resp_body)
                return
            resp_payload = chat_to_responses(chat_resp, req_payload.get("model"))
            entry.update({"status": status, "latency_ms": round((time.time() - self._t0) * 1000),
                          "resp": resp_payload, "upstream_chat_req": chat_req,
                          "upstream_chat_resp": chat_resp})
            self._log(entry)
            out = json.dumps(resp_payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)
            return

        resp, err = self._upstream_stream(chat_req)
        raw_dir = self.server.log_path.parent / f"{self.server.setup_name}.raw"
        raw_dir.mkdir(parents=True, exist_ok=True)
        raw_path = raw_dir / f"{ts_iso().replace(':', '').replace('+', 'Z')}.sse"
        raw_handle = open(raw_path, "a", encoding="utf-8")
        if resp is None:
            raw_handle.close()
            entry.update({"status": err["status"], "latency_ms": round((time.time() - self._t0) * 1000),
                          "resp": {"_raw": err["body"].decode("utf-8", errors="replace")[:2000]}})
            self._log(entry)
            self.send_response(err["status"])
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(err["body"])))
            self.end_headers()
            self.wfile.write(err["body"])
            return

        self.send_response(err["status"])
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()

        translator = StreamTranslator(req_payload.get("model"))
        n_chunks = 0
        try:
            self.wfile.write(translator.begin())
            self.wfile.flush()
            for line in resp:
                raw_handle.write(line.decode("utf-8", errors="replace"))
                raw_handle.flush()
                text = line.decode("utf-8", errors="replace").strip()
                if not text.startswith("data:"):
                    continue
                text = text[5:].strip()
                if not text or text == "[DONE]":
                    continue
                try:
                    payload = json.loads(text)
                except json.JSONDecodeError:
                    continue
                n_chunks += 1
                translated = translator.feed(payload)
                if translated:
                    self.wfile.write(translated)
                    self.wfile.flush()
            self.wfile.write(translator.finish_events())
            self.wfile.write(translator.completed())
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            try:
                conn.close()
            except Exception:
                pass
            raw_handle.close()

        entry.update({"status": err["status"], "latency_ms": round((time.time() - self._t0) * 1000),
                      "resp": {"_translated_stream": True, "chunks": n_chunks,
                               "content_chars": sum(len(c) for c in translator.content),
                               "tool_calls": len(translator.tools)},
                      "upstream_chat_req": chat_req,
                      "upstream_chat_resp": {"_raw_sse": str(raw_path), "chunks": n_chunks}})
        self._log(entry)

    def _translate_responses_ws(self) -> None:
        """WebSocket transport for /v1/responses: handshake, read request frame,
        stream translated events as text frames."""
        key = self.headers.get("Sec-WebSocket-Key", "")
        self.send_response(101)
        self.send_header("Upgrade", "websocket")
        self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", ws_accept_key(key))
        self.end_headers()
        self.wfile.flush()

        sock = self.connection
        entry = {"event": "exchange", "method": "WS", "path": "/v1/responses", "transport": "websocket"}
        raw_dir = self.server.log_path.parent / f"{self.server.setup_name}.raw"
        raw_dir.mkdir(parents=True, exist_ok=True)
        raw_path = raw_dir / f"{ts_iso().replace(':', '').replace('+', 'Z')}.ws"
        raw_handle = open(raw_path, "a", encoding="utf-8")

        try:
            opcode, payload = ws_read_frame(sock)
            if opcode in (0x8, 0x9, 0xA):  # close/ping/pong — nothing to translate
                raw_handle.close()
                return
            try:
                req_payload = json.loads(payload.decode("utf-8", errors="replace") or b"{}")
            except json.JSONDecodeError:
                req_payload = {}
            entry["model"] = req_payload.get("model")
            entry["req"] = req_payload
            chat_req = responses_to_chat(req_payload)
            stream = bool(req_payload.get("stream"))

            def send_events(buf: bytes) -> None:
                for ev in split_sse_events(buf):
                    text = ev.decode("utf-8", errors="replace")
                    if text.startswith("event:") and chr(10) in text:
                        text = text.split(chr(10), 1)[1]
                    if text.startswith("data:"):
                        text = text[5:].strip()
                    if not text or text == "[DONE]":
                        continue
                    ws_send_frame(sock, 0x1, text.encode("utf-8"))

            if not stream:
                status, resp_body, _ = forward("POST", "/v1/chat/completions",
                                               json.dumps(chat_req).encode(),
                                               self.server.openai_target, dict(self.headers))
                try:
                    chat_resp = json.loads(resp_body.decode("utf-8", errors="replace"))
                except json.JSONDecodeError:
                    chat_resp = {}
                if status >= 400:
                    ws_send_frame(sock, 0x1, json.dumps({"type": "response.failed",
                                                         "response": {"error": {"message": chat_resp.get("error", {}).get("message", "upstream error")}}}).encode())
                    entry.update({"status": status, "resp": chat_resp})
                else:
                    resp_payload = chat_to_responses(chat_resp, req_payload.get("model"))
                    ws_send_frame(sock, 0x1, json.dumps({"type": "response.completed", "response": resp_payload}).encode())
                    ws_send_frame(sock, 0x1, json.dumps({"type": "response.done", "response": resp_payload}).encode())
                    ws_close(sock)
                    entry.update({"status": status, "resp": resp_payload})
                entry.update({"latency_ms": round((time.time() - self._t0) * 1000),
                              "upstream_chat_req": chat_req, "upstream_chat_resp": chat_resp})
                self._log(entry)
                raw_handle.close()
                return

            # streaming over WS
            resp, err = self._upstream_stream(chat_req)
            if resp is None:
                ws_send_frame(sock, 0x1, json.dumps({"type": "response.failed", "response": {
                    "error": {"message": err["body"].decode("utf-8", errors="replace")[:500]}}}).encode())
                entry.update({"status": err["status"], "resp": {"_error": True}})
                self._log(entry)
                raw_handle.close()
                return

            translator = StreamTranslator(req_payload.get("model"))
            n_chunks = 0
            try:
                send_events(translator.begin())
                for line in resp:
                    raw_handle.write(line.decode("utf-8", errors="replace"))
                    raw_handle.flush()
                    text = line.decode("utf-8", errors="replace").strip()
                    if not text.startswith("data:"):
                        continue
                    text = text[5:].strip()
                    if not text or text == "[DONE]":
                        continue
                    try:
                        payload = json.loads(text)
                    except json.JSONDecodeError:
                        continue
                    n_chunks += 1
                    translated = translator.feed(payload)
                    if translated:
                        send_events(translated)
                    if not ws_handle_incoming(sock):
                        break
                send_events(translator.finish_events())
                send_events(translator.completed())
                ws_close(sock)
            except (ConnectionError, BrokenPipeError, OSError):
                pass
            finally:
                try:
                    conn.close()
                except Exception:
                    pass
                raw_handle.close()
            entry.update({"status": err["status"], "latency_ms": round((time.time() - self._t0) * 1000),
                          "resp": {"_translated_stream": True, "chunks": n_chunks,
                                   "content_chars": sum(len(c) for c in translator.content),
                                   "tool_calls": len(translator.tools)},
                          "upstream_chat_req": chat_req,
                          "upstream_chat_resp": {"_raw_ws": str(raw_path), "chunks": n_chunks}})
            self._log(entry)
        except Exception as exc:
            entry.update({"event": "forward_error", "error": str(exc)})
            self._log(entry)
            try:
                raw_handle.close()
            except Exception:
                pass

    def do_POST(self):  # noqa: N802
        self._route("POST", self.path)

    def do_GET(self):  # noqa: N802
        self._route("GET", self.path)

    def log_message(self, *args):  # silence default stderr logging
        pass


class ProxyServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, addr, setup_name: str, log_path: Path, openai_target: str, anthropic_target: str):
        self.setup_name = setup_name
        self.log_path = log_path
        self.openai_target = openai_target
        self.anthropic_target = anthropic_target
        super().__init__(addr, ProxyHandler)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--setup", required=True)
    ap.add_argument("--openai-target", default="https://integrate.api.nvidia.com/v1")
    ap.add_argument("--anthropic-target", default="https://integrate.api.nvidia.com/anthropic")
    ap.add_argument("--log-dir", default="logs/api")
    ap.add_argument("--rate-limit", type=float, default=25.0,
                    help="max upstream requests/min (NVIDIA account limit is ~5 RPM on this key; "
                         "run 1-2 setups at 2-3 RPM each and the controller at ~1.5)")
    ap.add_argument("--burst", type=float, default=5.0,
                    help="token-bucket burst size")
    args = ap.parse_args()

    global UPSTREAM_BUCKET
    UPSTREAM_BUCKET = TokenBucket(rate_per_min=args.rate_limit, burst=args.burst)

    log_dir = Path(args.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"{args.setup}.jsonl"

    server = ProxyServer(("0.0.0.0", args.port), setup_name=args.setup, log_path=log_path,
                         openai_target=args.openai_target, anthropic_target=args.anthropic_target)
    print(f"[api_log_proxy] {args.setup} :{args.port} -> {args.openai_target} | log {log_path}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
