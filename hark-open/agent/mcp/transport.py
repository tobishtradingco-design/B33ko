"""MCP transports (stdlib only).

StdioTransport: launches the server as a subprocess; JSON-RPC 2.0 messages are one
JSON object per line on stdin/stdout (UTF-8, no embedded newlines). stderr is drained
into a bounded buffer (it is logging, never protocol). A reader thread matches
responses to pending requests by id, answers server pings, and records notifications.

HttpTransport: Streamable HTTP. Every client message is an HTTP POST to the one MCP
endpoint with Accept: application/json, text/event-stream. A request is answered
either with a JSON body or with an SSE stream that eventually carries the response.
Notifications are answered with 202. The server may assign Mcp-Session-Id on the
initialize response; the client echoes it on every later request, and a 404 on a
request carrying it means the session expired (re-initialise). After initialisation
the negotiated MCP-Protocol-Version header is sent on every request. close() sends
DELETE to end the session (best effort)."""
import json
import queue
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from .protocol import (METHOD_NOT_FOUND, McpAuthRequired, McpProtocolError,
                       McpSessionExpired, McpTimeout, McpTransportError)

LOOPBACK = ("127.0.0.1", "localhost", "::1")


def _dumps(msg):
    return json.dumps(msg, separators=(",", ":"), ensure_ascii=False)


def _server_request_reply(msg):
    """Reply for a server->client request. We declare no client capabilities, so
    only ping (and an empty roots list) are answered; everything else is refused."""
    method = msg.get("method")
    if method == "ping":
        return {"jsonrpc": "2.0", "id": msg["id"], "result": {}}
    if method == "roots/list":
        return {"jsonrpc": "2.0", "id": msg["id"], "result": {"roots": []}}
    return {"jsonrpc": "2.0", "id": msg["id"],
            "error": {"code": METHOD_NOT_FOUND, "message": f"client does not support {method}"}}


def _is_response(msg):
    return isinstance(msg, dict) and "id" in msg and "method" not in msg and (
        "result" in msg or "error" in msg)


# --------------------------------------------------------------------------- stdio
class StdioTransport:
    kind = "stdio"

    def __init__(self, command, cwd=None, env=None, stderr_limit=65536):
        if isinstance(command, str) or not command:
            raise ValueError("stdio command must be a non-empty argv list")
        self.command = list(command)
        self.cwd = cwd
        self.env = env
        self.stderr_limit = stderr_limit
        self.proc = None
        self.stderr_tail = ""
        self.notifications = []
        self.bad_lines = 0
        self._pending = {}
        self._plock = threading.Lock()
        self._wlock = threading.Lock()
        self._closed = True

    @property
    def alive(self):
        return bool(self.proc) and self.proc.poll() is None and not self._closed

    def open(self):
        try:
            self.proc = subprocess.Popen(
                self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, cwd=self.cwd, env=self.env)
        except (OSError, ValueError) as e:
            raise McpTransportError(f"cannot start stdio server: {e}", sent=False)
        self._closed = False
        threading.Thread(target=self._read_loop, args=(self.proc,), daemon=True).start()
        threading.Thread(target=self._drain_stderr, args=(self.proc,), daemon=True).start()

    def _drain_stderr(self, proc):
        try:
            for raw in iter(proc.stderr.readline, b""):
                self.stderr_tail = (self.stderr_tail + raw.decode("utf-8", "replace"))[
                    -self.stderr_limit:]
        except (OSError, ValueError):
            pass

    def _read_loop(self, proc):
        try:
            for raw in iter(proc.stdout.readline, b""):
                line = raw.decode("utf-8", "replace").strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except ValueError:
                    self.bad_lines += 1  # servers must not log to stdout; ignore
                    continue
                self._dispatch(msg)
        except (OSError, ValueError):
            pass
        finally:
            self._closed = True
            self._fail_pending(McpTransportError("stdio server closed its output"
                                                 + self._stderr_hint(), sent=True))

    def _stderr_hint(self):
        tail = self.stderr_tail.strip().splitlines()[-1:] if self.stderr_tail else []
        return f" (stderr: {tail[0][:200]})" if tail else ""

    def _dispatch(self, msg):
        msgs = msg if isinstance(msg, list) else [msg]
        for m in msgs:
            if not isinstance(m, dict):
                continue
            if _is_response(m):
                with self._plock:
                    q = self._pending.pop(m["id"], None)
                if q:
                    q.put(m)
            elif "method" in m and "id" in m:
                try:
                    self.send(_server_request_reply(m))
                except McpTransportError:
                    pass
            elif "method" in m:
                self.notifications.append(m)
                del self.notifications[:-100]

    def _fail_pending(self, exc):
        with self._plock:
            pend, self._pending = self._pending, {}
        for q in pend.values():
            q.put(exc)

    def send(self, msg):
        if not self.alive:
            raise McpTransportError("stdio server is not running", sent=False)
        data = (_dumps(msg) + "\n").encode("utf-8")
        with self._wlock:
            try:
                self.proc.stdin.write(data)
                self.proc.stdin.flush()
            except (BrokenPipeError, OSError, ValueError) as e:
                self._closed = True
                raise McpTransportError(f"stdio write failed: {e}", sent=False)

    def notify(self, msg):
        self.send(msg)

    def request(self, msg, timeout):
        q = queue.Queue(1)
        with self._plock:
            self._pending[msg["id"]] = q
        try:
            self.send(msg)
        except McpTransportError:
            with self._plock:
                self._pending.pop(msg["id"], None)
            raise
        try:
            item = q.get(timeout=timeout)
        except queue.Empty:
            with self._plock:
                self._pending.pop(msg["id"], None)
            raise McpTimeout(f"no reply to {msg.get('method')} within {timeout}s")
        if isinstance(item, Exception):
            raise item
        return item

    def close(self):
        self._closed = True
        p, self.proc = self.proc, None
        if not p:
            return
        try:  # spec: close stdin, wait, then SIGTERM, then SIGKILL
            p.stdin.close()
        except OSError:
            pass
        for step in (lambda: None, p.terminate, p.kill):
            try:
                step()
                p.wait(timeout=2)
                break
            except subprocess.TimeoutExpired:
                continue
            except OSError:
                break
        for f in (p.stdout, p.stderr):
            try:
                f.close()
            except OSError:
                pass
        self._fail_pending(McpTransportError("transport closed", sent=True))


# --------------------------------------------------------------------------- http
def _opener_for(url):
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    if host in LOOPBACK:  # never route a local server through a proxy
        return urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return urllib.request.build_opener()


def iter_sse(readline, deadline=None):
    """Yield the data payload (str) of each SSE event from a readline() callable."""
    data = []
    while True:
        if deadline is not None and time.monotonic() > deadline:
            raise McpTimeout("SSE stream deadline passed")
        raw = readline()
        if not raw:
            if data:
                yield "\n".join(data)
            return
        line = raw.decode("utf-8", "replace").rstrip("\r\n")
        if line == "":
            if data:
                yield "\n".join(data)
            data = []
        elif line.startswith(":"):
            continue  # comment / keep-alive
        else:
            field, _, val = line.partition(":")
            if val.startswith(" "):
                val = val[1:]
            if field == "data":
                data.append(val)


class HttpTransport:
    kind = "http"

    def __init__(self, url, headers=None):
        scheme = urllib.parse.urlsplit(url or "").scheme
        if scheme not in ("http", "https"):
            raise ValueError("MCP HTTP url must be http(s)")
        self.url = url
        self.extra_headers = dict(headers or {})
        self.session_id = None
        self.protocol_version = None
        self.notifications = []
        self._opener = _opener_for(url)
        self.alive = False

    def open(self):
        self.alive = True
        self.session_id = None
        self.protocol_version = None

    def _headers(self):
        h = {"Content-Type": "application/json",
             "Accept": "application/json, text/event-stream"}
        h.update(self.extra_headers)
        if self.protocol_version:
            h["MCP-Protocol-Version"] = self.protocol_version
        if self.session_id:
            h["Mcp-Session-Id"] = self.session_id
        return h

    def _post(self, msg, timeout):
        req = urllib.request.Request(self.url, _dumps(msg).encode("utf-8"),
                                     self._headers(), method="POST")
        try:
            return self._opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", "replace")[:300]
            except Exception:
                pass
            if e.code == 404 and self.session_id:
                self.session_id = None
                raise McpSessionExpired("session expired (HTTP 404)")
            if e.code in (401, 403):
                raise McpAuthRequired(f"HTTP {e.code}: authentication required")
            raise McpTransportError(f"HTTP {e.code}: {body}", sent=e.code >= 500)
        except (socket.timeout, TimeoutError):
            raise McpTimeout(f"HTTP timeout after {timeout}s")
        except urllib.error.URLError as e:
            if isinstance(e.reason, (socket.timeout, TimeoutError)):
                raise McpTimeout(f"HTTP timeout after {timeout}s")
            raise McpTransportError(f"cannot reach MCP server: {e.reason}", sent=False)
        except (ConnectionError, OSError) as e:
            raise McpTransportError(f"HTTP connection failed: {e}", sent=False)

    def _capture_session(self, resp):
        sid = resp.headers.get("Mcp-Session-Id")
        if sid:
            if not all(0x21 <= ord(c) <= 0x7E for c in sid):
                raise McpProtocolError("server sent an invalid Mcp-Session-Id")
            self.session_id = sid

    def _handle_other(self, m):
        if isinstance(m, dict) and "method" in m and "id" in m:
            try:
                r = self._post(_server_request_reply(m), 10)
                r.close()
            except Exception:
                pass
        elif isinstance(m, dict) and "method" in m:
            self.notifications.append(m)
            del self.notifications[:-100]

    def request(self, msg, timeout):
        deadline = time.monotonic() + timeout
        resp = self._post(msg, timeout)
        try:
            self._capture_session(resp)
            ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if ctype == "text/event-stream":
                for data in iter_sse(resp.readline, deadline):
                    try:
                        payload = json.loads(data)
                    except ValueError:
                        continue
                    for m in payload if isinstance(payload, list) else [payload]:
                        if _is_response(m) and m.get("id") == msg["id"]:
                            return m
                        self._handle_other(m)
                raise McpTransportError("SSE stream ended before the response", sent=True)
            body = resp.read()
            if resp.status == 202 or not body.strip():
                raise McpProtocolError(f"empty reply (HTTP {resp.status}) to a request")
            try:
                payload = json.loads(body.decode("utf-8"))
            except ValueError:
                raise McpProtocolError("server reply is not JSON")
            for m in payload if isinstance(payload, list) else [payload]:
                if _is_response(m) and m.get("id") == msg["id"]:
                    return m
                self._handle_other(m)
            raise McpProtocolError("server reply did not contain the response id")
        except (socket.timeout, TimeoutError):
            raise McpTimeout(f"HTTP read timeout after {timeout}s")
        finally:
            try:
                resp.close()
            except Exception:
                pass

    def notify(self, msg, timeout=10):
        resp = self._post(msg, timeout)
        try:
            self._capture_session(resp)
            if resp.status not in (200, 202, 204):
                raise McpProtocolError(f"notification rejected: HTTP {resp.status}")
        finally:
            resp.close()

    def close(self):
        if self.session_id:
            req = urllib.request.Request(self.url, headers=self._headers(), method="DELETE")
            try:
                self._opener.open(req, timeout=5).close()
            except Exception:
                pass  # 405 means the server does not allow client-ended sessions
        self.session_id = None
        self.protocol_version = None
        self.alive = False
