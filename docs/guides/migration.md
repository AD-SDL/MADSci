# Migration Guide: Definition Files to Settings + Registry

## Overview

MADSci has transitioned from YAML definition files (`*.manager.yaml`, `*.node.yaml`) to a settings-based configuration system backed by environment variables and a local ID registry.

**As of v0.7.0, definition files are no longer supported.** Managers and nodes will not load, read, or write definition files. After upgrading, and before starting your lab, use the `madsci migrate` tool (added in v0.7.0) to convert your existing definition files to the new settings-based configuration.

## Why Migrate?

Definition files have several limitations:
- **Not 12-factor compliant**: Configuration should come from the environment, not checked-in YAML files.
- **ID management is fragile**: Manager IDs are embedded in YAML and can be lost or duplicated.
- **Hard to manage at scale**: Each manager requires a separate YAML file, making distributed deployments harder to configure.

The new system provides:
- **Environment variable configuration**: All structural config can be set via env vars or `.env` files.
- **Stable ID registry**: Component IDs are tracked in `.madsci/registry.json` (found via walk-up discovery from the current directory, falling back to `~/.madsci/`), surviving file changes.

## Quick Start

### 1. Scan Your Project

Run these commands from your lab directory:

```bash
cd /path/to/your/lab
madsci migrate scan
```

This finds all definition files and shows their migration status. If a definition file is missing from the list, rename it to end in `.manager.yaml` or `.node.yaml`. Move old copies out of your lab directory, because they would be converted too.

### 2. Preview the Migration

```bash
madsci migrate convert --all --dry-run
```

This shows what changes would be made without modifying any files.

### 3. Apply the Migration

```bash
madsci migrate convert --all --apply
```

This will:
- Create backups of all definition files (`.yaml.bak`)
- Register all component IDs in the local registry
- Generate settings files (such as `workcell.settings.yaml`, and `nodes/<node_name>/settings.yaml` for nodes)
- Add deprecation markers to the original files

### 4. Verify the Migration

```bash
madsci migrate status
```

Check that no files are "Pending". Migrated files are counted as "Deprecated".

### 5. Finalize

Once you've verified everything works:

```bash
madsci migrate finalize --apply
```

This removes the deprecated definition files (backups are preserved).

## Rollback

If something goes wrong:

```bash
madsci migrate rollback /path/to/your/lab
```

This restores all files from their `.bak` backups.

## Using the ID Registry

After migration, your component IDs are stored in the registry:

```bash
# List all registered components
madsci registry list

# Look up a specific component
madsci registry resolve "Example Workcell"

# Export the registry
madsci registry export --output registry-backup.json

# Import a registry
madsci registry import registry-backup.json
```

### Registry Resolution in Managers

Managers can optionally resolve their identity from the registry at startup. Enable this with:

```bash
# In your .env file
WORKCELL_ENABLE_REGISTRY_RESOLUTION=true
WORKCELL_MANAGER_NAME="Example Workcell"
```

When enabled, the manager will:
1. Look up its ID in the registry by name
2. If found, use the registered ID (ensuring consistency across restarts)
3. If not found, generate a new ID and register it

## Configuration Equivalents

### Before (Definition YAML)

```yaml
# example_workcell.manager.yaml
name: Example Workcell
manager_type: workcell_manager
manager_id: 01JK7069DXAKAMWE0PDX6EY1PC
description: An example workcell
nodes:
  liquidhandler_1: http://localhost:2000/
  robotarm_1: http://localhost:2002/
```

### After (Environment Variables)

```bash
# .env
WORKCELL_MANAGER_NAME="Example Workcell"
WORKCELL_MANAGER_DESCRIPTION="An example workcell"
WORKCELL_ENABLE_REGISTRY_RESOLUTION=true
WORKCELL_NODES='{"liquidhandler_1": "http://localhost:2000/", "robotarm_1": "http://localhost:2002/"}'

# Manager ID is now in .madsci/registry.json (project-local via walk-up discovery)
```

### Structural Config Settings

Some definition fields can now be set as environment variables:

| Manager | Definition Field | Settings Equivalent |
|---------|-----------------|-------------------|
| Workcell | `nodes` | `WORKCELL_NODES` (JSON dict) |
| Location | `locations` | `LOCATION_LOCATIONS_FILE` (path to YAML) |
| Location | `transfer_capabilities` | `LOCATION_TRANSFER_CAPABILITIES_FILE` (path to YAML) |
| Resource | `default_templates` | `RESOURCE_DEFAULT_TEMPLATES_FILE` (path to YAML) |

## Troubleshooting

### "No manager configuration found"
Ensure configuration is provided via environment variables, `.env` files, or `settings.yaml`. Definition files are no longer loaded.

### "Registry lock conflict"
Another process may be using the same component name. Check with `madsci registry list` and use `madsci registry clean` to remove stale entries.

### "Migration failed for file X"
`madsci migrate convert` prints the error for each file. Common issues:
- File permissions preventing backup creation
- Invalid YAML in the definition file
- Missing required fields
