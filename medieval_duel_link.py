"""Local file-based duel lifecycle adapter. Never modifies the duel engine state."""
import json
import logging
from pathlib import Path
import time
import uuid

def bridge_root():
    # VBS deliberately overrides APPDATA and LOCALAPPDATA for Godot and its worker.
    # Both processes must derive this path from their shared source directory instead.
    return Path(__file__).resolve().parent / ".runtime" / "appdata" / "YugiohSimBridge"

def read_request(root):
    if root is None:
        return None
    try:
        req = json.loads((root / "request.json").read_text(encoding="utf-8"))
        if (isinstance(req, dict) and req.get("version") == 1
                and req.get("side") in ("attacker", "defender")
                and isinstance(req.get("id"), str) and len(req["id"]) == 32
                and all(c in "0123456789abcdef" for c in req["id"])):
            return req
    except (OSError, ValueError):
        pass
    return None

def publish(path, data):
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        temporary.write_text(json.dumps(data), encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)

class DuelLink:
    def __init__(self, root=None, enabled=True):
        self.root = (root if root is not None else bridge_root()) if enabled else None
        self.request = None
        self.attempt = None
        self.ended = False
        self.status = ""
        if self.root is not None:
            logging.info("Medieval bridge root: %s", self.root)

    def result_path(self, request):
        return self.root / ("result-" + request["id"] + ".json")

    def pending(self):
        req = read_request(self.root)
        return bool(req and not self.result_path(req).exists())

    def current(self):
        return self.request is not None and read_request(self.root) == self.request

    def event(self, kind, **details):
        if not self.current():
            return
        data = {"version": 1, "id": self.request["id"], "attempt": self.attempt,
                "event": kind, **details}
        path = self.root / ("event-" + self.request["id"] + "-" + str(time.time_ns()).zfill(20)
                            + "-" + uuid.uuid4().hex + ".json")
        try:
            publish(path, data)
            logging.info("Medieval bridge event: %s", data)
        except OSError:
            logging.exception("Medieval bridge event could not be written: %s", kind)

    def started(self, command):
        old = self.request if self.current() else None
        if self.request and not self.ended:
            self.abandon("new duel")
        req = read_request(self.root)
        self.request = req if req and not self.result_path(req).exists() and (command == "start" or old == req) else None
        self.attempt = uuid.uuid4().hex if self.request else None
        self.ended = False
        self.status = ""
        if self.request:
            self.event("STARTED", command=command)
        elif self.root is not None:
            logging.info("Duel started without a pending Medieval bridge request: %s", self.root)

    def observe(self, result):
        if not self.current():
            return ""
        if self.ended or result is None:
            return self.status
        if not isinstance(result, dict) or "winner" not in result:
            return ""
        winner = result["winner"]
        if winner is None:
            self.ended = True
            self.status = "Medieval II: draw - replay the duel. Battle is still pending."
            self.event("DRAW")
            return self.status
        if type(winner) is not int or winner not in (0, 1):
            self.status = "Medieval II: unrecognized duel result; no battle result sent."
            self.event("ERROR", message=self.status)
            return self.status
        outcome = "WIN" if winner == 0 else "LOSS"
        path = self.result_path(self.request)
        try:
            if not path.exists():
                publish(path, {"version": 1, "id": self.request["id"], "outcome": outcome,
                               "attempt": self.attempt})
            self.ended = True
            self.status = "Medieval II: duel result delivered."
            self.event("FINISHED", outcome=outcome)
        except OSError as exc:
            self.status = "Medieval II: could not write result; battle remains pending."
            self.event("ERROR", message=str(exc))
            logging.exception("Medieval bridge final result could not be published")
        return self.status

    def abandon(self, reason):
        if self.current() and not self.ended:
            self.event("ABANDONED", reason=reason)
        self.request = None
        self.attempt = None
        self.ended = False
        self.status = ""
