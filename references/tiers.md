# Triage before presenting choices

Default paths only. Treat every inventory row as evidence, never permission. KiB comes from du -skx. Rows overlap and APFS clones, snapshots and hard links distort savings. Recheck any unavailable row locally. Never sum parent and child. Do not expand a selection to siblings.

- A. Review regenerable package caches, browser downloads, DerivedData (rebuild cost), and CLI history. Confirm projects are idle and dependencies can be downloaded again. Preserve offline packages, pnpm stores with linked consumers, Go modules, toolchains and unknown versions. For native Claude CLI the PATH executable must resolve to an actual version file in the versions folder. Age only suggests history. Check every launcher, pin and running process manually. Keep active, rollback and ambiguous versions. Custom wrappers and alternate install roots are unsupported. Review Trash contents individually in Finder, never empty wholesale. Time Machine snapshots are protected.
- A updates. Inspect ShipIt staging, Electron updater pending folders and timestamps. Skip anything modified within seven days, open, scheduled, incomplete or uncertain. Never remove the entire updater or its state file. Check alternate app-specific layouts manually.
- B. Library inventory includes preferences, containers, Removed App Backups and hidden directories. Verify uninstall with the user, app bundle, helpers, launch state and vendor instructions. Shared stores, saved state, documents, backups and hidden configuration stay protected. Chat history and attachments may live under opaque names. Protect all messenger data even without a chat flag.
- C. Only top-level regular Downloads ISO, DMG and PKG files qualify for review. Verify provenance, contents, replaceability and that images are unmounted. Protect all other files, personal images, backups and firmware regardless of extension.
- D. Inspect one exact iOS or watchOS DeviceSupport version, model or IDE history entry at a time. Confirm device needs, model availability, unsaved edits and backup first. Never select an entire developer or IDE directory. Protect Docker disks, Parallels, VM packages and vm_bundles everywhere.
- E. Startup, links, background tasks and permissions are manual only. Never count them as savings.

## Required storage scopes

Use one `--scope` followed by space-separated names. Omitted and invalid scopes stop before the baseline. Select only requested checks. Never run a wider inventory and filter its output. Report unscanned paths as outside scope.

- A `caches` measures only fixed paths including DerivedData. `versions` checks the native CLI directory and PATH. `updates` enumerates Library/Caches and Library/Application Support to find updater directories. Chat matches are protected before inspecting staging, regardless of age. `trash` measures Trash. `snapshots` counts local snapshots.
- B `apps` inventories Library locations. `dots` separately lists Home and Library and measures hidden directories, including potentially sensitive data and Trash. These broad checks require corresponding scope.
- C `installers` lists Downloads top-level names and inspects matching installer candidates only.
- D `developer` measures configured developer paths. `vm` separately measures protected VM paths.
- E has separate scripts. Never include E implicitly.
