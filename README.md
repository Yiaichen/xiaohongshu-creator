# xiaohongshu-creator

PandaEnglish / LingoAce 少儿英语外教小红书笔记自动创作 Skill（Claude Code / Codex）。
品牌笔记 + 投放笔记（四子类），基于本地爆款知识库参考迁移生成标题/正文/标签，并调 apiyi 出整图配图。

> 这是给团队用的安装/更新说明。技能本身的用法由 `SKILL.md` + `references/` 驱动，Claude 触发后自动读取。

## 安装（团队成员）

克隆到 Claude Code 的全局技能目录：
```bash
git clone <REPO_URL> ~/.claude/skills/xiaohongshu-creator
```
（可选）同时给 Codex 用，建个软链：
```bash
ln -s ~/.claude/skills/xiaohongshu-creator ~/.codex/skills/xiaohongshu-creator
```
重启 / 重开 Claude Code 即可被识别。

## 更新

作者 push 后，团队成员拉取即可（软链会一起生效）：
```bash
cd ~/.claude/skills/xiaohongshu-creator && git pull
```

## 前置

- **图像 key（出图必需）**：`export APIYI_IMAGE_API_KEY=...`（apiyi，模型 gpt-image-2-all；与文本 key 不同）。或出图时 `--env-file <你的.env>`。
- **Python**：`requests` + `Pillow`（出图用），其余仅标准库。
- **抓爆款正文（可选增强）**：默认零依赖（Jina Reader 兜底）。装了 `xiaohongshu-cli` 并起 bridge 则抓得更全（含互动数/视频笔记）。

## 维护者：发布与改动

- 改完直接 `git commit && git push`，团队 `git pull` 即更新。
- 重新打 `.skill` 包（发给不用 git 的人）：`python3 ~/.claude/skills/skill-creator/scripts/package_skill.py .`
- **不要提交密钥**；真实素材放 `assets/brand/pandaenglish/photos/`（已被 .gitignore 忽略）。

目录结构与各文件职责见 `SKILL.md` 的「导航」「脚本」两节。
