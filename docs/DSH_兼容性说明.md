# DeepSeek Harness 兼容性说明

本插件使用 DeepSeek Harness 官方文档定义的可安装 Bundle 结构：

- Bundle package `package.json` 声明 `dsh.bundle.patch`。
- `cordis.patch.yml` 使用 `insert` 增量注册插件行。
- 插件模块导出 `name`、`inject`、`Config` 和 `apply`。
- 使用 `ctx.tools.register(defineTool(...))` 注册 Harness Tool。
- Skill 采用带 YAML frontmatter 的 `<skill-name>/SKILL.md` 目录包。

目标 DSH 版本范围：`>=0.3.0-rc.4`（详见 `plugin/package.json`）。DeepSeek Harness 仍处于 Developer Preview，官方可能进行破坏性变更。若目标版本的 `@deepseek-ai/dsh-tools`、Cordis、Schemastery 或 Bundle loader 契约发生变化，应依照目标安装版文档更新 peer 版本与 Tool API。

推荐首次安装后执行：

```bash
dsh plugin --profile web add ./plugin
dsh --profile web --dump-config
dsh --profile web
```

`--dump-config` 应能看到 `dsh-muse-image-video-studio` 所在 bundle 层及 `muse-image-video-studio` 插件行。随后在 UI 新会话调用 `muse_studio_health` 验证 Bridge 连通。
