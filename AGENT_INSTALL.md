# 只安装 EasySlides

用户要求更新或升级时，转到[更新说明](https://easyslides.scansci.com/AGENT_UPDATE.md)。重复安装会保留旧版。

已在当前宿主启用时，直接报告版本和安装方式。只选当前宿主一条路径。

- **DeepSeek Harness** 运行 `dsh plugin --profile desktop add easyslides`。Web 配置用 `web`。按宿主提示启用即可。
- **Codex、Qoder、Claude Code、通用 Skills** 分别将下方的 `TARGET` 替换为 `codex`、`qoder`、`claude`、`agents`。其他支持 SKILL.md 的宿主可用 `--skills-dir "<宿主的技能目录>"`。

有 npx 且用户未提供安装包时，替换 TARGET 后只运行一次以下命令。安装需要 Node.js 和 npm。

```sh
npx --yes --ignore-scripts easyslides@latest install TARGET
```

**备用安装方式**（没有 npx 或用户明确提供了安装包时使用）。收到 ZIP 时解压到临时目录，直接使用里面的 `install.mjs`。已有源码时使用 `dsh/install.mjs`。两者都没有时，将
[安装器](https://raw.githubusercontent.com/Rimagination/easyslides/main/dsh/install.mjs)
下载到新的临时目录，保存为 `install.mjs`，无需把脚本内容输出到对话。GitHub 不可用时可用[站点副本](https://easyslides.scansci.com/install.mjs)。
在脚本所在目录用 Node.js 和 npm 执行一次以下命令。

```sh
node install.mjs bootstrap TARGET
```

只需报告返回的 `installed` 或 `already_installed`、版本及方式。Codex 优先注册原生插件，缺少插件命令时安装用户 Skill。其他宿主使用用户 Skill。提示用户在新会话使用。Python 环境留到首次制作。

**到此结束。** 出错只报告具体原因和一个下一步，保留已有文件。不要循环重试、克隆仓库、读制作文档、跑 doctor、装 Python 依赖或渲染器、配置 API、执行测试或制作样片。
