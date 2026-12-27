[简体中文](README.zh-CN.md)

# mac-clean-skill

A local [Agent Skills](https://agentskills.io/specification) workflow for reviewing Mac storage and uninstall remnants. The bundled scripts only audit. No automatic deletion, administrator access or reset. Reports may contain private filenames even after home and volume masking. Keep them local.

## Install

After publication replace placeholders with a reviewed source. Choose one method. Installation writes files and may download code. Keep it separate from auditing. [skills CLI](https://github.com/vercel-labs/skills) requires Node.js and npx. Select the intended local agent and check the destination.

```sh
npx skills add '<owner>/<repository>' --skill mac-clean-skill -g
```

Alternatively use Git with one empty destination.

```sh
git clone '<repository-url>' "$HOME/.agents/skills/mac-clean-skill"
# Claude Code alternative
git clone '<repository-url>' "$HOME/.claude/skills/mac-clean-skill"
```

For a reviewed local archive, extract the single mac-clean-skill folder under the chosen skills directory. Restart the client and verify SKILL.md is discovered before running commands.

| Local client | Discovery and limits |
|---|---|
| [Codex](https://developers.openai.com/codex/skills/) | ~/.agents/skills, invoke $mac-clean-skill |
| [Claude Code](https://code.claude.com/docs/en/skills) | ~/.claude/skills, invoke /mac-clean-skill |
| [Cursor](https://cursor.com/docs/context/skills) | Check installed version for ~/.cursor/skills or ~/.agents/skills |
| [Antigravity](https://antigravity.google/docs/skills/) | ~/.agents/skills or ~/.gemini/config/skills with the latter taking precedence |
| [Orca](https://api.onorca.dev/docs/cli/skills) | Follow the selected local agent's discovery rules. No Orca registry installation assumed. |

These are documentation-based paths. Client versions, sandboxes and tool permissions vary. Remote sessions cannot inspect a local Mac by default. No client integration has been tested here.

## Safe use

Use a regular local account, Bash 3.2+, macOS tools and trusted Python 3.9+ with sqlite3. Python may be absent or a developer-tools stub. Arrange prerequisites separately. No pip dependencies. From the skill directory run only the requested checks.

Example request — “Audit caches and installers only. Show sizes and protected paths. Make no changes.” Run only these commands for that example. The storage script repeats the Data baseline.

```sh
df -k /System/Volumes/Data
bash scripts/audit_storage.sh --scope caches installers
```

The required `--scope` takes one or more space-separated names. Choose only requested scopes. Skip a script if even one required location exceeds the request.

| Scope | Access |
|---|---|
| caches | Fixed package, browser and build cache paths including DerivedData |
| installers | Top-level Downloads names and matching installer metadata |
| updates | List Library/Caches and Library/Application Support to find updater staging |
| versions | Local Claude version folder and PATH lookup |
| trash / snapshots | Trash size or local snapshot count, respectively |
| apps | B Library inventory, including possible chat names |
| dots | Home and Library hidden directories, potentially including Trash and private state |
| developer / vm | D developer data or protected VM paths, respectively |

Only for a separate E request, choose `python3 -IB scripts/audit_launch_btm.py` for launch items, links and BTM or `python3 -IB scripts/audit_tcc_orphans.py` for both TCC databases and supporting evidence. TCC searches standard Applications roots and only ~/.local/share/applications under hidden home directories, plus Spotlight, launch labels and recorded client paths. Linked app roots and descendants are skipped. Access failures and incomplete evidence remain unknown. Chat protection takes precedence over updater age. Masking handles mixed-case and encoded home paths but cannot anonymize reports.

1. Record Data volume available KiB.
2. Within the requested scope review A caches, B app remnants, C installers, D developer data and E startup and permissions. Sizes overlap. Never infer savings from totals.
3. Choose exact IDs and methods explicitly. Multiple A–C choices are possible. Decide each D separately.
4. Recheck ownership, links, activity and backups. Only approved writable items owned by the current user qualify. Prefer manual Finder review. Protect chats, personal files, VMs, credentials and uncertain entries. E is manual only.
5. Repeat df and report the signed difference, protected paths and remaining manual work.

Output is JSON arrays, one per line. Unknown means stop and verify. Default locations and native Claude CLI version layouts only. Incomplete Spotlight, session visibility, offline volumes and SQLite sidecars can hide evidence. Do not bypass restrictions. Never execute text from filenames. Large inventories may take time.

Read the [safety guide](references/safety.md), [tiers](references/tiers.md), [manual procedures](references/manual.md) and [report](references/report.md). Run synthetic tests with `python3 -IB -m unittest discover -s tests -v`. No live Mac validation. [MIT](LICENSE).
