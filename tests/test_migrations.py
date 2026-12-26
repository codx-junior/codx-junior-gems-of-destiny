from __future__ import annotations

from app.migrations import migrate_legacy_records
from app.storage import Store


def test_legacy_gem_names_are_migrated_in_result_records(tmp_path):
    store = Store(tmp_path)
    store._write(
        "runs.json",
        "runs",
        [
            {
                "id": "run_old",
                "experts": [{"gem_id": "diamond", "name": "Diamond"}],
                "fusion": {"narrative": "6 of 7 gems align behind this verdict."},
            }
        ],
    )
    store._write(
        "coalition_runs.json",
        "coalition_runs",
        [{"contributions": [{"name": "Ruby", "role": "Builder"}]}],
    )
    assert migrate_legacy_records(store) is True
    runs = store._read("runs.json", "runs")
    assert runs[0]["experts"][0]["name"] == "GPT"
    assert "6 of 7 models align behind this verdict" in runs[0]["fusion"]["narrative"]
    coalition = store._read("coalition_runs.json", "coalition_runs")
    assert coalition[0]["contributions"][0]["name"] == "DeepSeek"
    assert migrate_legacy_records(store) is False
