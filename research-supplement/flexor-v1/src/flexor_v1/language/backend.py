"""Bounded local Ollama adapter. It never grants tools to generated text."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import threading
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlsplit

from ..errors import FlexorError

_LOCK = threading.Lock()
_WINDOWS_BRIDGE = r'''
import json,sys,urllib.request,time
request=json.load(sys.stdin)
endpoint=request.pop("_endpoint")
expected_digest=request.pop("_expected_digest", "")
from urllib.parse import urlsplit
u=urlsplit(endpoint)
if u.hostname not in {"127.0.0.1","localhost","::1"} or u.scheme!="http" or u.path!="/api/chat":
    raise ValueError("Only local Ollama chat is allowed")
start=time.perf_counter()
with urllib.request.urlopen(endpoint.replace("/api/chat","/api/tags"),timeout=10) as tags_response:
    tags=json.load(tags_response)["models"]
selected=[m for m in tags if m.get("name")==request["model"] or m.get("model")==request["model"]]
if len(selected)!=1: raise ValueError("Configured local model is missing or ambiguous")
actual_digest=selected[0]["digest"]
if expected_digest and actual_digest!=expected_digest: raise ValueError("Configured model digest does not match the installed model")
r=urllib.request.Request(endpoint,data=json.dumps(request).encode(),headers={"Content-Type":"application/json"})
with urllib.request.urlopen(r,timeout=180) as response: result=json.load(response)
result["bridge_elapsed_s"]=time.perf_counter()-start
result["verified_model_digest"]=actual_digest
print(json.dumps(result,ensure_ascii=True))
'''


@dataclass(frozen=True)
class ModelConfig:
    endpoint: str = "http://127.0.0.1:11434/api/chat"
    model: str = "qwen2.5-coder:14b"
    transport: str = "http"
    windows_python: str = "python.exe"
    model_digest: str = "9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849"
    quantization: str = "Q4_K_M"
    context: int = 8192
    max_tokens: int = 2048
    seed: int = 1729
    timeout_s: int = 200
    keep_alive: str = "15m"

    @classmethod
    def load(cls, path=None):
        if path:
            data = json.loads(Path(path).read_text())
            return cls(**data)
        if os.name == "nt":
            return cls(transport="http")
        # A Linux host can explicitly use native localhost; auto-detection never
        # probes external services or account endpoints.
        transport = os.environ.get("FLEXOR_LOCAL_TRANSPORT", "http")
        return cls(transport=transport)


class LocalModel:
    def __init__(self, config: ModelConfig | None = None, receipt_dir=None):
        self.config = config or ModelConfig.load()
        self.receipt_dir = Path(receipt_dir) if receipt_dir else None
        u = urlsplit(self.config.endpoint)
        if u.hostname not in {"127.0.0.1", "localhost", "::1"} or u.scheme != "http" or u.path != "/api/chat":
            raise FlexorError("nonlocal_backend_forbidden", "Only a local Ollama /api/chat endpoint is supported.")
        if self.config.transport not in {"http", "windows_python"}:
            raise FlexorError("unsupported_transport", "Local transport must be http or windows_python.")

    def generate(self, system: str, user: str, schema: dict, *, purpose="compile", max_tokens=None):
        request = {
            "model": self.config.model, "stream": False,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "format": schema, "keep_alive": self.config.keep_alive,
            "options": {"temperature": 0, "seed": self.config.seed,
                        "num_ctx": self.config.context, "num_predict": max_tokens or self.config.max_tokens},
        }
        receipt = {"purpose": purpose, "backend": "real_local_ollama", "config": asdict(self.config),
                   "request": request, "started_at_unix": time.time(),
                   "prompt_sha256": hashlib.sha256((system + "\n" + user).encode()).hexdigest(),
                   "schema_sha256": hashlib.sha256(json.dumps(schema, sort_keys=True).encode()).hexdigest()}
        start = time.perf_counter()
        try:
            with _LOCK:
                if self.config.transport == "windows_python":
                    p = subprocess.run([self.config.windows_python, "-c", _WINDOWS_BRIDGE],
                                       input=json.dumps({**request, "_endpoint": self.config.endpoint, "_expected_digest": self.config.model_digest}),
                                       text=True, capture_output=True, timeout=self.config.timeout_s)
                    if p.returncode:
                        raise FlexorError("local_model_process_failed", p.stderr[-3000:], status="failed")
                    response = json.loads(p.stdout)
                else:
                    with urllib.request.urlopen(self.config.endpoint.replace("/api/chat", "/api/tags"), timeout=10) as tags_response:
                        installed = json.load(tags_response)["models"]
                    selected = [m for m in installed if m.get("name") == self.config.model or m.get("model") == self.config.model]
                    if len(selected) != 1 or (self.config.model_digest and selected[0]["digest"] != self.config.model_digest):
                        raise FlexorError("local_model_digest_mismatch", "Configured model is missing or its installed digest changed.", status="unsupported")
                    req = urllib.request.Request(self.config.endpoint, data=json.dumps(request).encode(),
                                                 headers={"Content-Type": "application/json"})
                    with urllib.request.urlopen(req, timeout=self.config.timeout_s) as r:
                        response = json.load(r)
                    response["verified_model_digest"] = selected[0]["digest"]
            receipt["response"] = response
            if not response.get("done") or response.get("done_reason") == "length":
                raise FlexorError("local_model_truncated", "Local model exhausted its bounded output budget.", status="failed")
            parsed = json.loads(response["message"]["content"])
            import jsonschema
            jsonschema.validate(parsed, schema)
            receipt["status"] = "schema_valid"
            receipt["parsed"] = parsed
            return parsed, receipt
        except FlexorError as e:
            receipt["status"] = e.status
            receipt["error"] = {"reason_code": e.reason_code, "message": str(e)}
            raise
        except (OSError, subprocess.SubprocessError, ValueError, KeyError) as e:
            receipt["status"] = "failed"
            receipt["error"] = {"reason_code": "local_model_unavailable", "message": str(e)}
            raise FlexorError("local_model_unavailable", str(e), status="unsupported") from e
        except Exception as e:
            receipt["status"] = "rejected"
            receipt["error"] = {"reason_code": "local_model_schema_rejected", "message": str(e)[:3000]}
            raise FlexorError("local_model_schema_rejected", str(e)[:3000]) from e
        finally:
            receipt["elapsed_s"] = time.perf_counter() - start
            if self.receipt_dir:
                self.receipt_dir.mkdir(parents=True, exist_ok=True)
                name = f"llm_{time.time_ns()}_{purpose}.json"
                (self.receipt_dir / name).write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
