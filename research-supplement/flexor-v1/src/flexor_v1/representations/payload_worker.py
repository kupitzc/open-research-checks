"""Process boundary for payload-only moment queries, with query-time read audit.

Only the selected coefficients and query are admitted. No archive/DB paths,
original probabilities, evaluation fixtures or source resolver are passed.
This access guard is defensive instrumentation, not OS-level filesystem isolation.
"""
from __future__ import annotations
import json
import os
import resource
import sys
from .moments import query
from flexor_v1.errors import FlexorError


def main():
    message = json.loads(sys.stdin.buffer.read())
    permitted = {"kind", "schema_version", "axes", "domains", "coordinate", "dtype", "moments", "radii", "anchor", "basis_version", "max_order", "loss", "cost"}
    if set(message) != {"view", "query_axes", "fields", "options"} or set(message["view"]) - permitted:
        print(json.dumps({"status": "rejected", "payload": {}, "worker": {"reason_code": "nonallowlisted_payload"}}))
        return
    # Omit even descriptive metadata: the numeric query needs only these fields.
    view = {k: message["view"][k] for k in ("kind", "axes", "domains", "coordinate", "moments", "radii", "anchor")}
    accesses = []
    def audit(event, args):
        if event == "open":
            accesses.append({"event": "open", "path": str(args[0]), "allowed": False})
            raise PermissionError("Query-only worker has no source-read capability")
        if event in {"os.listdir", "os.scandir", "subprocess.Popen", "socket.connect"}:
            accesses.append({"event": event, "allowed": False})
            raise PermissionError("Query-only worker accepts payload computation only")
    sys.addaudithook(audit)
    try:
        result = query(view, message["query_axes"], message["fields"], **message["options"])
    except FlexorError as exc:
        result = {"status": exc.status, "payload": {}, "diagnostics": {"reason_code": exc.reason_code, "message": str(exc)}}
    result["worker"] = {"pid": os.getpid(), "mode": "payload_only", "source_capability": False,
                        "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                        "query_time_access_log": accesses, "source_reads": 0,
                        "isolation": "separate_process_and_read_audit_not_OS_sandbox",
                        "runtime_imports": "shared NumPy/Python code imported before query audit",
                        "input_fields": sorted(view)}
    print(json.dumps(result, allow_nan=False, sort_keys=True))


if __name__ == "__main__":
    main()
