from __future__ import annotations
import hashlib
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def now():
    return datetime.now(timezone.utc).isoformat()


def uid(prefix):
    return f"{prefix}:{uuid4().hex}"


def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(obj):
    data = obj if isinstance(obj, bytes) else dumps(obj).encode()
    return hashlib.sha256(data).hexdigest()


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".staged-" + uuid4().hex)
    with temporary.open("x", encoding="utf-8") as f:
        f.write(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporary, path)


def finite_tree(obj):
    if isinstance(obj, float) and not math.isfinite(obj):
        raise ValueError("Nonfinite numeric value")
    if isinstance(obj, dict):
        for value in obj.values():
            finite_tree(value)
    elif isinstance(obj, (tuple, list)):
        for value in obj:
            finite_tree(value)
    return obj
