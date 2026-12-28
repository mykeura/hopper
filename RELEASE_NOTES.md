# Hopper v1.7.1

Hopper now starts with an empty catalog. [Add your first model](README.md#add-your-first-model)
using an ID you choose from OpenRouter. The first `add` saves only the IDs you
provide. A first `remove` leaves the catalog empty.

**Upgrading preserves your list**, including any previously bundled model.
Use `remove` with its ID to remove a single entry. **`reset` now clears the
entire catalog.**

## Fixes

- Concurrent CLI edits share a lock. Starting Hermes while adding a model
  can no longer overwrite that addition with a newly initialized catalog.
- If the Hermes cache lock is unavailable, Hopper skips the cache update.
  Your catalog changes are saved. Use **Refresh models** if needed.
- If the catalog cannot be created or decoded as UTF-8, the provider returns
  an empty list and leaves existing data intact. Check the file permissions
  and encoding if your list unexpectedly appears empty.
- The CLI and picker now use the same ID validation. Entries with missing
  parts such as `vendor/` and `/model` are rejected by the CLI and ignored by
  the picker. Imports accept UTF-8 files with a byte order mark.

## Installation

Update the entire plugin directory, including the new `hopper_catalog.py`
module, and restart Hermes. See the [installation guide](README.md#install-or-upgrade).
