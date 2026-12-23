# skill-of-comfy

面向 Windows 上 ComfyUI Desktop 的本地 Agent 技能。按目标选择工作流，填入自己的素材、提示与参数，再由脚本检查节点、提交任务并记录结果。仓库包含 45 份常用模板和 4 份旧任务兼容模板。

[技能入口](SKILL.md) · [工作流目录](wiki/index.md) · [参数与组合](wiki/compose.md) · [环境检查](wiki/instance.md)

## 多素材与视频验收

多段视频用 --sequence 声明剪辑顺序。后期成片用 finalize 绑定，再用 review --final 验收。反馈用 feedback 登记，report 恢复进度与交付证据。详见[制作、复用与反馈](wiki/production.md)。

先用 `inventory` 记录原始素材，再用 `routes` 比较候选，填写 choice 后给 draft 加 `--inventory sources.json`。有两个及以上外部输入槽的计划提交前需要清单。渲染后自动扫描主视频，背景变化、黑场、定格等仅提供观察线索。Agent 对照原素材与创作意图，通过连续播放判断转场和衔接。`review --release` 核对验收证据，`inspect-video` 可以单独扫描其他视频。详见[素材与选型](wiki/planning.md)和[验收与修订](wiki/review.md)。

## 从任务出发

| 想完成的任务 | 推荐入口 | 说明 |
|---|---|---|
| 生图、改图、设计布景 | `image`、`edit`、`krea-pair` | [美术与参考图](wiki/styles.md) |
| 四视图、表情和多参考角色短片 | `character-sheet`、`cw-character` | [角色设定与分窗短片](wiki/character.md) |
| 制作连续长镜头 | `20s`、`cw-story` | [Context Windows](wiki/20s.md) |
| 提取骨架、迁移动作 | `pose-map`、`pose`、`motion-long` | [姿态控制](wiki/motion.md) · [长动作](wiki/pose-long.md) |
| 重演多镜头剧情，控制道具和对白 | `drama`、`cw-drama` | [场景、关键帧和声音](wiki/drama.md) |

## MiniMax H3 视频

新视频草稿会提供模型专用的 `h3` 字段。脚本按编码节点组装提示词，`plan film.json --preview` 可离线查看各分支、窗口、引导帧和警告。渲染后用 `review` 记录检查范围，用 `revise` 建立修订版。旧计划不自动改写提示词。其他模型和非视频流程不需要这些字段。

[H3 提示词与接线](wiki/h3.md) · [验收与修订](wiki/review.md) · [离线回归测试](tests/test_h3.py)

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
.\comfy.cmd wiki planning
.\comfy.cmd wiki review
```

用 `stage` 暂存外部素材。在计划中填写动作片、首图、角色参考、提示词和各引导图。默认声音模式需要完整的同步音轨。仅设计时用 `.\comfy.cmd plan film.json` 检查计划。确定要生成时用 `--submit` 提交，超时后用同一文件加 `--resume` 接续。

如果通过 Agent 使用，把包含 [SKILL.md](SKILL.md) 的仓库根目录作为技能目录。建议把实际项目计划和输出保存在仓库外。

## 开源许可

本项目采用 [MIT License](LICENSE)。模型、第三方软件及用户素材遵循其各自的许可条款。
