"""Tiny JSON document store with atomic writes.

A prototype should be easy to run, inspect, and back up. Incidents and council
runs live in JSON files under GEMS_DATA_DIR, alongside open-council topics and
their coalition runs.
"""

from __future__ import annotations

import copy
import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Any


class StorageError(RuntimeError):
    pass


class Store:
    def __init__(self, data_dir: Path | str):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()

    # ── low-level document I/O ────────────────────────────────────────────
    def _path(self, filename: str) -> Path:
        return self.data_dir / filename

    def _read(self, filename: str, key: str) -> list[dict[str, Any]]:
        path = self._path(filename)
        if not path.exists():
            return []
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise StorageError(f"Could not read {filename}: {exc}") from exc
        items = payload.get(key, []) if isinstance(payload, dict) else []
        if not isinstance(items, list):
            raise StorageError(f"{filename} is not a valid store")
        return items

    def _write(self, filename: str, key: str, items: list[dict[str, Any]]) -> None:
        path = self._path(filename)
        payload = {"version": 1, "updated_at": _utc_now(), key: items}
        fd, tmp_name = tempfile.mkstemp(prefix=f".{filename}.", suffix=".tmp", dir=str(self.data_dir))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_name, path)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    # ── incidents ──────────────────────────────────────────────────────────
    def list_incidents(self) -> list[dict[str, Any]]:
        with self._lock:
            items = self._read("incidents.json", "incidents")
        return sorted(copy.deepcopy(items), key=lambda item: item.get("created_at", ""), reverse=True)

    def get_incident(self, incident_id: str) -> dict[str, Any] | None:
        with self._lock:
            for item in self._read("incidents.json", "incidents"):
                if item.get("id") == incident_id:
                    return copy.deepcopy(item)
        return None

    def add_incident(self, incident: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            items = self._read("incidents.json", "incidents")
            items.append(copy.deepcopy(incident))
            self._write("incidents.json", "incidents", items)
        return copy.deepcopy(incident)

    def add_incidents(self, incidents: list[dict[str, Any]]) -> None:
        with self._lock:
            items = self._read("incidents.json", "incidents")
            items.extend(copy.deepcopy(incidents))
            self._write("incidents.json", "incidents", items)

    def update_incident(self, incident_id: str, patch: dict[str, Any]) -> dict[str, Any] | None:
        with self._lock:
            items = self._read("incidents.json", "incidents")
            for item in items:
                if item.get("id") == incident_id:
                    item.update(copy.deepcopy(patch))
                    self._write("incidents.json", "incidents", items)
                    return copy.deepcopy(item)
        return None

    # ── council runs ───────────────────────────────────────────────────────
    def list_runs(self) -> list[dict[str, Any]]:
        with self._lock:
            items = self._read("runs.json", "runs")
        return sorted(copy.deepcopy(items), key=lambda item: item.get("created_at", ""), reverse=True)

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self._lock:
            for item in self._read("runs.json", "runs"):
                if item.get("id") == run_id:
                    return copy.deepcopy(item)
        return None

    def add_run(self, run: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            items = self._read("runs.json", "runs")
            items.append(copy.deepcopy(run))
            self._write("runs.json", "runs", items)
        return copy.deepcopy(run)

    def add_runs(self, runs: list[dict[str, Any]]) -> None:
        with self._lock:
            items = self._read("runs.json", "runs")
            items.extend(copy.deepcopy(runs))
            self._write("runs.json", "runs", items)

    def runs_for_incident(self, incident_id: str) -> list[dict[str, Any]]:
        return [run for run in self.list_runs() if run.get("incident_id") == incident_id]

    # ── open-council topics ────────────────────────────────────────────────
    def list_deliberations(self) -> list[dict[str, Any]]:
        with self._lock:
            items = self._read("deliberations.json", "deliberations")
        return sorted(copy.deepcopy(items), key=lambda item: item.get("created_at", ""), reverse=True)

    def get_deliberation(self, deliberation_id: str) -> dict[str, Any] | None:
        with self._lock:
            for item in self._read("deliberations.json", "deliberations"):
                if item.get("id") == deliberation_id:
                    return copy.deepcopy(item)
        return None

    def add_deliberation(self, deliberation: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            items = self._read("deliberations.json", "deliberations")
            items.append(copy.deepcopy(deliberation))
            self._write("deliberations.json", "deliberations", items)
        return copy.deepcopy(deliberation)

    def add_deliberations(self, deliberations: list[dict[str, Any]]) -> None:
        with self._lock:
            items = self._read("deliberations.json", "deliberations")
            items.extend(copy.deepcopy(deliberations))
            self._write("deliberations.json", "deliberations", items)

    def update_deliberation(self, deliberation_id: str, patch: dict[str, Any]) -> dict[str, Any] | None:
        with self._lock:
            items = self._read("deliberations.json", "deliberations")
            for item in items:
                if item.get("id") == deliberation_id:
                    item.update(copy.deepcopy(patch))
                    self._write("deliberations.json", "deliberations", items)
                    return copy.deepcopy(item)
        return None

    # ── coalition runs ─────────────────────────────────────────────────────
    def list_coalition_runs(self) -> list[dict[str, Any]]:
        with self._lock:
            items = self._read("coalition_runs.json", "coalition_runs")
        return sorted(copy.deepcopy(items), key=lambda item: item.get("created_at", ""), reverse=True)

    def get_coalition_run(self, run_id: str) -> dict[str, Any] | None:
        with self._lock:
            for item in self._read("coalition_runs.json", "coalition_runs"):
                if item.get("id") == run_id:
                    return copy.deepcopy(item)
        return None

    def add_coalition_run(self, run: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            items = self._read("coalition_runs.json", "coalition_runs")
            items.append(copy.deepcopy(run))
            self._write("coalition_runs.json", "coalition_runs", items)
        return copy.deepcopy(run)

    def add_coalition_runs(self, runs: list[dict[str, Any]]) -> None:
        with self._lock:
            items = self._read("coalition_runs.json", "coalition_runs")
            items.extend(copy.deepcopy(runs))
            self._write("coalition_runs.json", "coalition_runs", items)

    def coalition_runs_for_deliberation(self, deliberation_id: str) -> list[dict[str, Any]]:
        return [run for run in self.list_coalition_runs() if run.get("deliberation_id") == deliberation_id]


def _utc_now() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
