"""Export OpenAPI JSON specs from all MADSci manager services.

The managers run on in-memory databases, so no services need to be running.

Usage:
    python scripts/export_openapi.py          # Export specs to docs/api-specs/
    python scripts/export_openapi.py --check  # Check committed specs are up-to-date
"""

import argparse
import importlib
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any
from unittest.mock import patch

from madsci.common.db_handlers import (
    InMemoryCacheHandler,
    InMemoryDocumentStorageHandler,
)
from madsci.common.db_handlers.object_storage_handler import (
    InMemoryObjectStorageHandler,
)
from madsci.common.db_handlers.postgres_handler import SQLiteHandler
from madsci.common.openapi_utils import deduplicate_discriminated_unions

# Manager registry: (display_name, module_path, class_name, output_filename)
MANAGERS = [
    ("Lab Manager", "madsci.squid.lab_server", "LabManager", "lab-manager.json"),
    (
        "Event Manager",
        "madsci.event_manager.event_server",
        "EventManager",
        "event-manager.json",
    ),
    (
        "Experiment Manager",
        "madsci.experiment_manager.experiment_server",
        "ExperimentManager",
        "experiment-manager.json",
    ),
    (
        "Resource Manager",
        "madsci.resource_manager.resource_server",
        "ResourceManager",
        "resource-manager.json",
    ),
    (
        "Data Manager",
        "madsci.data_manager.data_server",
        "DataManager",
        "data-manager.json",
    ),
    (
        "Workcell Manager",
        "madsci.workcell_manager.workcell_server",
        "WorkcellManager",
        "workcell-manager.json",
    ),
    (
        "Location Manager",
        "madsci.location_manager.location_server",
        "LocationManager",
        "location-manager.json",
    ),
]

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "docs" / "api-specs"


def in_memory_databases(class_name: str, temp_dir: str) -> dict[str, Any]:
    """Return the constructor arguments that keep a manager off external databases."""
    if class_name == "LabManager":
        return {}
    if class_name == "ResourceManager":
        from madsci.resource_manager.resource_interface import (  # noqa: PLC0415
            ResourceInterface,
        )

        # * Given only a postgres_handler, the manager still checks the version of the
        # * configured Postgres database
        handler = SQLiteHandler(url=f"sqlite:///{temp_dir}/resources.db")
        return {"resource_interface": ResourceInterface(postgres_handler=handler)}

    databases: dict[str, Any] = {
        "document_handler": InMemoryDocumentStorageHandler(database_name=class_name)
    }
    if class_name == "DataManager":
        databases["object_storage_handler"] = InMemoryObjectStorageHandler()
    if class_name in ("WorkcellManager", "LocationManager"):
        databases["cache_handler"] = InMemoryCacheHandler()
    if class_name == "WorkcellManager":
        databases["start_engine"] = False
    return databases


def export_spec(display_name: str, module_path: str, class_name: str) -> dict | None:
    """Import a manager, create its FastAPI app, and return the OpenAPI schema."""
    try:
        module = importlib.import_module(module_path)
        manager_cls = getattr(module, class_name)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            # * Keep these managers out of the user's own registry
            registry = {"MADSCI_REGISTRY_PATH": f"{temp_dir}/registry.json"}
            with patch.dict(os.environ, registry):
                manager = manager_cls(**in_memory_databases(class_name, temp_dir))
                app = manager.create_server()
                return deduplicate_discriminated_unions(app.openapi())
    except Exception as exc:
        print(f"  ERROR: Failed to export {display_name}: {exc}", file=sys.stderr)
        return None


def export_all() -> dict[str, dict]:
    """Export OpenAPI specs for all managers. Returns {filename: spec_dict}."""
    results = {}
    for display_name, module_path, class_name, output_filename in MANAGERS:
        print(f"  Exporting {display_name}...")
        spec = export_spec(display_name, module_path, class_name)
        if spec is not None:
            results[output_filename] = spec
    return results


def write_specs(specs: dict[str, dict]) -> None:
    """Write OpenAPI spec dicts to JSON files in the output directory."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for filename, spec in specs.items():
        output_path = OUTPUT_DIR / filename
        output_path.write_text(json.dumps(spec, indent=2) + "\n")
        print(f"  Wrote {output_path}")


def check_specs(specs: dict[str, dict]) -> bool:
    """Compare generated specs against committed specs. Returns True if up-to-date."""
    all_match = True
    for filename, spec in specs.items():
        committed_path = OUTPUT_DIR / filename
        generated_json = json.dumps(spec, indent=2) + "\n"
        if not committed_path.exists():
            print(f"  MISSING: {committed_path}")
            all_match = False
        else:
            committed_json = committed_path.read_text()
            if committed_json != generated_json:
                print(f"  DRIFT: {committed_path} differs from generated spec")
                all_match = False
            else:
                print(f"  OK: {committed_path}")
    return all_match


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export OpenAPI specs from MADSci managers"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check committed specs match generated specs (exit non-zero on drift)",
    )
    args = parser.parse_args()

    print("Exporting OpenAPI specs from MADSci managers...")
    specs = export_all()

    if len(specs) < len(MANAGERS):
        print(
            f"ERROR: Only {len(specs)}/{len(MANAGERS)} specs could be exported.",
            file=sys.stderr,
        )
        sys.exit(1)

    if args.check:
        print("\nChecking committed specs...")
        if check_specs(specs):
            print("\nAll specs are up-to-date.")
        else:
            print(
                "\nSpecs are out of date! Run 'python scripts/export_openapi.py' to update.",
                file=sys.stderr,
            )
            sys.exit(1)
    else:
        print("\nWriting specs...")
        write_specs(specs)
        print(f"\nExported {len(specs)}/{len(MANAGERS)} specs to {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
