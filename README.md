# skill-of-comfy

面向 Windows 上 ComfyUI Desktop 的本地 Agent 技能。按目标选择工作流，填入自己的素材、提示与参数，再由脚本检查节点、提交任务并记录结果。仓库包含 42 份常用模板和 4 份旧任务兼容模板。

[技能入口](SKILL.md) · [工作流目录](wiki/index.md) · [参数与组合](wiki/compose.md) · [环境检查](wiki/instance.md)

## 从任务出发

| 想完成的任务 | 推荐入口 | 说明 |
|---|---|---|
| 生图、改图、设计布景 | `image`、`edit`、`krea-pair` | [美术与参考图](wiki/styles.md) |
| 制作连续长镜头 | `20s`、`cw-story` | [Context Windows](wiki/20s.md) |
| 提取骨架、迁移动作 | `pose-map`、`pose`、`motion-long` | [姿态控制](wiki/motion.md) · [长动作](wiki/pose-long.md) |
| 重演多镜头剧情，控制道具和对白 | `drama`、`cw-drama` | [场景、关键帧和声音](wiki/drama.md) |

## 运行环境

当前版本按 ComfyUI Desktop 的 H3-Dual 实例编写，实测 ComfyUI 0.49.2。默认检查 8188 端口、CUDA 设备编号 1、离线模式及禁用自定义节点的配置。入口使用该实例的 Python 虚拟环境。其他安装布局或单 GPU 机器需要先核对 [启动入口](comfy.cmd) 和 [实例配置检查](scripts/instance.py)。

仓库不含权重、原始素材或生成的成片。请按[模型搭配说明](wiki/models.md)自行准备所需模型。工作流卡片中的历史产物名仅用于说明验证来源。

## 快速开始

在 PowerShell 中执行以下命令。已有本地副本时直接进入仓库目录。

```powershell
git clone https://github.com/EEAGG/skill-of-comfy.git
Set-Location skill-of-comfy
.\comfy.cmd find 剧情
.\comfy.cmd params cw-drama
.\comfy.cmd draft film.json drama --guides "48,96,150"
```

用 `stage` 暂存外部素材。在计划中填写动作片、首图、角色参考、提示词和各引导图。默认声音模式需要完整的同步音轨。仅设计时用 `.\comfy.cmd plan film.json` 检查计划。确定要生成时用 `--submit` 提交，超时后用同一文件加 `--resume` 接续。

如果通过 Agent 使用，把包含 [SKILL.md](SKILL.md) 的仓库根目录作为技能目录。建议把实际项目计划和输出保存在仓库外。

## 开源许可

本项目采用 [MIT License](LICENSE)。模型、第三方软件及用户素材遵循其各自的许可条款。
