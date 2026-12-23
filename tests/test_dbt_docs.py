"""Documentation rules for the dbt project, checked from the parsed manifest (no warehouse needed).

* every model states its grain ("Grain:") in its description
* every model, column, semantic model and metric has a non-empty description
* if `dbt docs generate` was run, every column that really exists is documented
"""

import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DBT_DIR = ROOT / "dbt"
DBT = ROOT / ".venv" / "bin" / "dbt"


@pytest.fixture(scope="module")
def manifest(tmp_path_factory):
    target = tmp_path_factory.mktemp("target")
    dbt = str(DBT) if DBT.exists() else "dbt"
    subprocess.run([dbt, "parse", "--target-path", str(target)], cwd=DBT_DIR, check=True, capture_output=True)
    return json.loads((target / "manifest.json").read_text())


def models(manifest):
    return {k: v for k, v in manifest["nodes"].items() if v["resource_type"] == "model"}


def test_every_model_states_its_grain(manifest):
    missing = [n["name"] for n in models(manifest).values() if "Grain:" not in (n["description"] or "")]
    assert not missing, f"no 'Grain:' in the description of: {missing}"


def test_every_model_and_declared_column_is_described(manifest):
    undocumented = []
    for node in models(manifest).values():
        if not (node["description"] or "").strip():
            undocumented.append(node["name"])
        undocumented += [f"{node['name']}.{c['name']}" for c in node["columns"].values()
                         if not (c.get("description") or "").strip()]
    assert not undocumented, f"missing descriptions: {undocumented}"


def test_every_semantic_model_and_metric_is_described(manifest):
    items = list(manifest["semantic_models"].values()) + list(manifest["metrics"].values())
    assert len(manifest["metrics"]) >= 5 and len(manifest["semantic_models"]) >= 3
    missing = [i["name"] for i in items if not (i.get("description") or "").strip()]
    assert not missing, f"missing descriptions: {missing}"


def test_every_model_column_is_declared_in_yaml(manifest):
    catalog_path = DBT_DIR / "target" / "catalog.json"
    if not catalog_path.exists():
        pytest.skip("run `dbt docs generate` first to compare with the real columns")
    catalog = json.loads(catalog_path.read_text())["nodes"]
    gaps = []
    for uid, node in models(manifest).items():
        real = {c.lower() for c in catalog[uid]["columns"]} if uid in catalog else set()
        gaps += [f"{node['name']}.{c}" for c in sorted(real - {c.lower() for c in node["columns"]})]
    assert not gaps, f"columns that exist but are not documented: {gaps}"
