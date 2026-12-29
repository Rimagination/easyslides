# 只更新当前 Agent 的 EasySlides

先从当前 Agent 已加载的插件或 Skill 路径确认安装来源和版本。只走匹配的一条路径。若存在多个副本，先确认生效的是哪一个。不要卸载、覆盖自定义文件或另装一份。只需更新插件，跳过制稿文档、Python、doctor 和渲染测试。

## 通过 EasySlides 快速安装

适用于 Codex 的 `easyslides@easyslides-npm` 或指向 `~/.easyslides/agent/runtime` 的用户 Skill。该目录的上一级有 `.easyslides-install-v1` 标记。需要 Node.js 和 npm。

1. 将[最新安装器](https://raw.githubusercontent.com/Rimagination/easyslides/main/dsh/install.mjs)下载到新的临时目录，保存为 `install.mjs`。GitHub 不通时用[官网副本](https://easyslides.scansci.com/install.mjs)。用户提供了新版小安装包时直接解压使用。旧版 1.2.7 的内置命令只有安装功能，重复 `install` 会沿用旧版。
2. 在临时目录中只运行对应的一条命令。按原来的安装位置选择，不能把 Codex 原生插件改成共用 Skill。

| 原安装方式 | 更新命令 |
| --- | --- |
| Codex 原生插件或 Codex 快速安装的 Skill | `node install.mjs update codex` |
| Qoder 用户 Skill | `node install.mjs update qoder` |
| Claude Code 用户 Skill | `node install.mjs update claude` |
| 共用 Agent Skills | `node install.mjs update agents` |
| 自定义技能目录 | `node install.mjs update --skills-dir "<原技能目录>"` |

3. 读取单行 JSON。`up_to_date` 表示已是 npm 最新稳定版，无需下载运行包。`updated` 表示已更新并核验。报告 `previousVersion` → `version`、安装方式和返回的 `backup` 路径（如有）。多个用户 Skill 共用运行目录。Codex 原生插件有独立缓存，需要用 `update codex` 刷新它。

## DeepSeek Harness 的 npm 插件

沿用原 profile。对已初始化且完全退出的 Desktop，在外部终端执行 `dsh plugin --profile desktop add easyslides@latest`，再用 `dsh plugin --profile desktop list easyslides --depth 0` 核对版本。Web 将两处 `desktop` 换为 `web`。若当前 Agent 就在运行中的 Desktop 内，请引导用户使用宿主插件管理器更新，勿自行关闭应用。核对原配置中插件已启用。

## 早期安装

- **直接加载 Git 仓库的 Skill**。只在实际使用的仓库中操作。确认远端为 `Rimagination/easyslides`、当前为跟踪 `origin/main` 的 `main` 且 `git status --porcelain` 为空，才运行 `git pull --ff-only origin main`。核对 HEAD 与刚获取的远端提交一致，读取 `.codex-plugin/plugin.json` 的版本。报告源码提交，源码版可能领先 npm。
- **Codex 其他插件市场**。用 `codex plugin list --marketplace <原市场名> --json` 确认已启用的插件、版本和来源。Git 市场运行 `codex plugin marketplace upgrade <原市场名>`。本地市场若直接引用官方仓库，按上一条更新该仓库。仅在确认来源包含新版后用 `codex plugin add easyslides@<原市场名> --json` 刷新插件，复查插件列表中的版本和启用状态。
- **Qoder 原生 ZIP、手工复制或改过的 Skill**。通过原来源的更新功能处理。若无法确认来源、发现用户改动或缺少可用的新版包，保留原文件，报告路径和所需的下一步。不要直接写入宿主缓存。

完成后告知用户在新会话使用。失败时说明具体原因和一个可行的下一步，停止重试。未核实生效版本时不要宣称更新成功。
