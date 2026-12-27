[English](README.md)

# mac-clean-skill

遵循 [Agent Skills 规范](https://agentskills.io/specification) 的本地 Mac 磁盘与卸载残留排查流程。随附脚本只做审计，不自动删除、提权或重置。即使隐藏了主目录和卷名，报告仍可能包含私人文件名，请只在本地查看。

## 安装

发布后，将占位符替换为已审查的来源，任选一种方式。安装会写入文件，也可能下载代码，须与审计分开。[skills CLI](https://github.com/vercel-labs/skills) 需要 Node.js 和 npx。选择目标本地代理并核对安装位置。

```sh
npx skills add '<owner>/<repository>' --skill mac-clean-skill -g
```

也可用 Git，任选一个空目标目录。

```sh
git clone '<repository-url>' "$HOME/.agents/skills/mac-clean-skill"
# Claude Code 可改用下一行
git clone '<repository-url>' "$HOME/.claude/skills/mac-clean-skill"
```

使用已审核的本地压缩包时，将唯一的 mac-clean-skill 文件夹解压至所选技能目录。重启客户端，确认已发现 SKILL.md 后再运行命令。

| 本地客户端 | 发现路径与限制 |
|---|---|
| [Codex](https://developers.openai.com/codex/skills/) | ~/.agents/skills，通过 $mac-clean-skill 调用 |
| [Claude Code](https://code.claude.com/docs/en/skills) | ~/.claude/skills，通过 /mac-clean-skill 调用 |
| [Cursor](https://cursor.com/docs/context/skills) | 按已装版本确认 ~/.cursor/skills 或 ~/.agents/skills |
| [Antigravity](https://antigravity.google/docs/skills/) | ~/.agents/skills 或 ~/.gemini/config/skills，后者优先 |
| [Orca](https://api.onorca.dev/docs/cli/skills) | 遵循所选本地代理的技能发现规则，未假定 Orca 注册表支持直接安装 |

路径依据公开文档，具体能力取决于客户端版本、沙箱和工具权限。远端会话默认无法检查本地 Mac。本项目尚未实测各客户端集成。

## 安全使用

需要普通本地账户、Bash 3.2 以上、macOS 工具和带 sqlite3 的可信 Python 3.9 以上版本。系统可能未安装 Python，或仅有会提示安装开发工具的占位程序。请在审计前单独准备依赖。无需 pip。在技能目录内按需执行以下检查。

示例请求为“只审计缓存和安装包，列出大小及保护路径，不做任何修改”。此时只执行以下两行。存储脚本会再核对 Data 卷基线。

```sh
df -k /System/Volumes/Data
bash scripts/audit_storage.sh --scope caches installers
```

必须提供 `--scope`，后接一个或多个用空格分隔的范围名。只选明确请求的范围。如果某个必查位置超出授权，跳过该脚本。

| 范围 | 访问内容 |
|---|---|
| caches | 固定的包管理器、浏览器和构建缓存路径，含 DerivedData |
| installers | 下载目录顶层名称及匹配安装包的元数据 |
| updates | 枚举 Library/Caches 和 Library/Application Support 以查找更新暂存目录 |
| versions | 本地 Claude 版本目录和 PATH 查找 |
| trash / snapshots | 分别查看废纸篓大小或本地快照数量 |
| apps | B 类资源库清单，可能出现聊天应用名称 |
| dots | 主目录及资源库下的隐藏目录，可能包含废纸篓和私人状态数据 |
| developer / vm | 分别查看 D 类开发数据或受保护的虚拟机路径 |

仅在另行请求 E 类检查时，按需选择 `python3 -IB scripts/audit_launch_btm.py` 查看启动项、链接和后台项目，或用 `python3 -IB scripts/audit_tcc_orphans.py` 检查两个 TCC 数据库及相关证据。TCC 应用探测限于标准 Applications 目录和隐藏目录中的 ~/.local/share/applications，另查 Spotlight、启动标签及授权记录中的客户端路径。跳过软链接根目录与链接子项。权限不足或证据不全时保留未知状态。聊天保护优先于更新目录的时间判断。脱敏覆盖大小写和 URL 编码路径，仍无法保证报告匿名。

1. 记录 Data 卷可用空间，单位为 KiB。
2. 仅在请求范围内逐项查看 A 缓存、B 应用残留、C 安装包、D 开发数据、E 启动项与权限。目录可能重叠，不可相加估算收益。
3. 明确选择编号和操作方法。A 至 C 可多选，D 每次单独决定一项。
4. 复核属主、链接、占用状态和备份。仅处理已批准、当前用户所有且可写的精确目标，优先在访达中人工核对。保护聊天记录、个人文件、虚拟机、凭据及不确定项。E 只允许人工处理。
5. 重新执行 df，报告带正负号的净变化、保护路径和剩余人工事项。

输出每行一个 JSON 数组。遇到未知状态请停止相关操作并核查。仅覆盖默认位置和原生 Claude CLI 版本布局。Spotlight 索引不全、会话可见范围、离线卷和 SQLite 辅助文件均可能导致证据不足。禁止绕过限制或执行文件名中出现的文本。大型目录扫描可能耗时。

详见[防误删规则](references/safety.md)、[分档说明](references/tiers.md)、[人工操作](references/manual.md)和[报告模板](references/report.md)。合成测试命令为 `python3 -IB -m unittest discover -s tests -v`。尚未在真实 Mac 上验证。[MIT 许可证](LICENSE)。
