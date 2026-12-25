---
name: comfyui-desktop
description: 在 Windows 本机用 ComfyUI Desktop 制作和修订图像、短剧与长视频。适合需要 MiniMax H3 或 H3-Image 分镜、线稿上色、灰度稿上色、可视化站位、素材管理、Krea2 与 ControlNet 工作流、任务预检、渲染或音画验收的请求。
---

# ComfyUI Desktop 影像制作

从用户已有的剧本、素材、任务或成片继续。先分清本次交付是创作方案、可执行计划、生成结果还是验收意见。只做设计或检查时保持离线，不触发采样。用户明确要求核对本机节点时可做实时预检。

## 找到入口

命令相对于本文件同目录的 [comfy.cmd](comfy.cmd)。从项目目录调用它，计划、素材清单与输出留在项目目录。后文命令省略启动器。

```powershell
$comfy = "<技能目录>\comfy.cmd"
& $comfy find 双人
& $comfy params pose-cast
```

用 `wiki 主题名` 查看对应指南，`show 模板名` 查看接线和依赖。只读当前决策需要的内容。

| 当前任务 | 按需读取 | 要解决的问题 |
|---|---|---|
| 已有任务、修改意见或交片 | [制作与反馈](references/production.md) · [验收](references/review.md) | 先用 `report 任务.json` 确认版本、缺项和可复用结果 |
| 剧本、分镜、文戏与动作 | [改编](references/story.md) · [镜头与表演](references/shots.md) | 确定观众此刻应知道什么，哪些信息要留到后面 |
| 画站位、查版本、核原句和节拍 | [场面调度](references/staging.md) · [连续性](references/continuity.md) · [工作台](references/board.md) | 用 `board 分镜.json --out 新目录` 出图和报告。需要任务草稿时加 `--draft` |
| 多份外部素材、选图和组合 | [素材选型](references/planning.md) · [目录](references/index.md) · [组合](references/compose.md) | 用实际素材角色匹配端口、时间锚点和输出 |
| 线稿、灰度稿上色或参考配色 | [白底线稿](references/coloring.md) · [灰度填色稿](references/grayscale.md) | 先辨认原稿的明暗作用。用 `inkcheck` 核对线形或局部明暗，合成前检查色块位置 |
| 生图、改图、角色或道具 | [资产制作](references/assets.md) · [美术](references/styles.md) · [角色设定](references/character.md) | 判断要保持身份、结构、构图还是局部像素 |
| H3 视频、对白与长镜头 | [提示与接线](references/h3.md) · [剧情重演](references/drama.md) · [分窗](references/20s.md) | 根据真实分支写提示，区分镜头、生成段和采样窗口 |
| 姿态控制与动作迁移 | [动作](references/motion.md) · [长动作](references/pose-long.md) | 区分动作原片、已有骨架、外观参考与声音 |
| 裁切、拼接与混音 | [实拍剪辑](references/measured-edit.md) · [成片时间轴](references/production.md) | 用 `cutcheck 剪辑单.json` 核对源帧、事件及剪辑余量 |
| 模型选择、参数与运行异常 | [模型](references/models.md) · [参数](references/parameters.md) · [实例](references/instance.md) | 核对实际安装与报错，保留用户实例配置 |

## 创作与校验

分开记录用户约定、素材能证明的事实与待试的拍法。只锁定确认过的原句、事件或时长。站位不清时画图，换图时沿派生关系查影响。保留有意的越轴、跨场、倒叙、重复或画外声。检查结果定位到具体镜头，说明如何通过画面或声音验证。不要把一组样片的镜长、切点或引导帧当作通用规则。

## 从计划到交付

- **素材与计划**　多份输入先用 `inventory` 盘点，实际查看后填写观察、角色和场景约束，再用 `routes` 比选并记录 choice。用 `stage` 暂存选中的输入。普通任务用 `draft 任务.json 模板名`，有清单时加 `--inventory 素材.json`。已有任务草稿可直接检查。
- **预检**　含 h3 的步骤按编码器实际接线填结构化字段。用 `plan 任务.json --preview` 核对绑定、对白、引导点、剪辑范围和 blocks_submit。纯原生要求先查 `status`，在运行中的实例上给预检和提交都加 `--native-only`。自定义 API 图用 `run`。缺依赖时说明影响，未经授权不改实例、下载权重或安装插件。
- **执行**　用户要求生成时用 `plan 任务.json --submit`。超时先查状态，用同一任务 `--resume`，避免重复入队。收到已有视频的修改要求时用 `feedback` 登记，再决定 `revise` 或重新绑定后期文件。
- **验收**　视频经过剪辑、修补或混音后，用 `finalize` 绑定实际成片，后续 `review` 加 `--final`。分别报告渲染状态、抽帧范围、连续播放与试听证据。缺失项明确留待复核。用 `report` 核对交付条件，delivery_ready 为真时才执行 `review --release`。
