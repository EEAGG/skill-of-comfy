# ComfyUI Desktop 影像制作

这个仓库维护一套名为 `comfyui-desktop` 的 Codex 技能。面向 Windows 上的 ComfyUI Desktop，支持 H3-Image、H3 视频、Krea2 与 ControlNet。可从一份剧本、一组素材、已有任务或成片开始。

[技能入口](SKILL.md) · [工作流索引](references/index.md) · [线稿上色](references/coloring.md) · [灰度稿上色](references/grayscale.md) · [分镜工作台](references/board.md) · [运行环境](references/instance.md) · [成片验收](references/review.md)

## 使用技能

H3 可选 [Mie-Tela 后端](references/mie-tela.md) 和[分段续接](references/mie-segments.md)。54 个模板中，40 个可直接选插件，3 个需明确开启分段实验，另 11 个沿用原生节点。用 `.\comfy.cmd mie` 查兼容性。以 H3-Dual 的 Python 运行 `tools/package_mie.py --live` 检查全目录并输出 `dist/mie-tela-workflows.zip`，不入队。省略 `--live` 只检查本地接线。

仓库根目录是唯一维护入口。安装时将技能目录命名为 `comfyui-desktop`，确保其直接包含 `SKILL.md`。如使用打包版，解压后保留同名目录。已经在本地使用仓库时，无需另外复制开发副本。

> 用 $comfyui-desktop 把这场戏做成可调整机位的分镜，保留原句，允许调整切点。给出本机任务草稿，先做离线预检。

在技能目录打开 PowerShell，也可以直接使用 `comfy.cmd`。以下示例无需参考媒体，不会提交渲染。输出目录须是新路径。

```powershell
.\comfy.cmd find 分镜
.\comfy.cmd wiki board
.\comfy.cmd board assets/board/empty-seat.json --out ..\seat-v1 --draft
.\comfy.cmd plan ..\seat-v1\plan.json --preview
```

打开 `..\seat-v1\board.html` 调整《空座》的两组桌边机位。导出改稿后以 JSON 复核。另一个[《雾灯》示例](assets/board/fog-board.json)演示可复用资产、派生关系和多图挂载。旧命令中的 `examples/board/` 仍可读取随库示例。

## 按任务查找

| 需求 | 从这里开始 |
|---|---|
| 分镜、站位、口型、动作 | [编剧](references/story.md) · [表演](references/shots.md) · [调度](references/staging.md) · [剧情重演](references/drama.md) |
| 人设、场景、道具、版本复核 | [美术](references/styles.md) · [角色](references/character.md) · [资产制作](references/assets.md) · [版本追踪](references/continuity.md) |
| 多份素材、镜头组合与模型 | [选型](references/planning.md) · [组合](references/compose.md) · [模型](references/models.md) · [H3 提示词](references/h3.md) |
| 分窗长镜头、姿态迁移 | [分窗](references/20s.md) · [动作](references/motion.md) · [长动作](references/pose-long.md) |
| 实拍剪辑、配音、交付或返修 | [源帧与裁切](references/measured-edit.md) · [制作与反馈](references/production.md) · [验收](references/review.md) |

## 环境边界

启动器使用本机 H3-Dual 实例的 Python 虚拟环境。当前实例配置核对 8188 端口、CUDA 设备编号 1、离线模式与节点来源。其他机器先核对 [启动器](comfy.cmd) 和[实例检查](scripts/instance.py)。`status` 只查状态。纯原生预检在运行中的实例上使用 `plan 任务.json --preview --native-only`。执行时同样加 `--native-only`。离线预检无法证明实际节点来源、权重可加载或最终画质。

## 源码与打包

| 位置 | 职责 |
|---|---|
| [SKILL.md](SKILL.md)、[agents/openai.yaml](agents/openai.yaml) | 触发条件、任务判断、界面名称与示例调用 |
| [references](references/index.md) | 按需读取的专题、参数卡和模板目录。保留 `wiki` 命令 |
| [scripts](scripts/comfy.py)、[comfy.cmd](comfy.cmd) | 命令入口、预检、执行与验收 |
| assets | API 图与 [board 示例](references/board-examples.md)使用的 JSON 和 HTML 模板 |
| tests、[tools](tools/package_skill.py) | 开发验证与可重复打包，不随运行包分发 |

在仓库根目录运行下列命令。测试使用 H3-Dual 的依赖，不提交生成任务。

```powershell
$python = "$env:LOCALAPPDATA\Comfy-Desktop\ComfyUI-Installs\H3-Dual\ComfyUI\.venv\Scripts\python.exe"
& $python -E -s -B -X utf8 -m unittest discover -s tests
& $python -E -s -B -X utf8 tools/package_skill.py
```

构建产物为 `dist/comfyui-desktop.zip`。计划、清单和成片建议保存在仓库外。分发包不含本机权重、原始参考图或成片。

源码使用 [MIT License](LICENSE)。模型、第三方软件和素材适用各自的许可条款。
