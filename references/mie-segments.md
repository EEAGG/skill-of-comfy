# H3 分段续接

普通任务保留原生。用户选择 Mie-Tela 时，先用 `mie 模板名` 核对 option、experimental 和 control。所有分段模板都用 Ref2VA V2。需要忠实复现全局采样、姿态或连续构图时，保留原生计划供对照。详见 [Mie-Tela](mie-tela.md) 和配套技能的 `wiki h3` 提示词指南。

| 需求 | 选择 | 重点复核 |
|---|---|---|
| 四段剧情、五个画面锚点 | `cw-story --backend mie-tela`，或 `20s` 自动把 keys5 接给 cw-story | FL2VA Turbo 8 步改为 Ref2VA Turbo 4 步。首图是全片参考并锁定首帧，后续锚点不增加 Picture 编号。 |
| 九图角色、三段动作 | `cw-character --backend mie-tela --segments` | 实验路线。保留九张参考、五个引导点以及各段动作，检查中间构图、手势和道具状态。 |
| 骨架控制 | `cw-pose --backend mie-tela --segments` | 实验路线。INT8。用 motion-long 时前一步 pose-map 仍用原生节点。 |
| 含动作和声音的剧情重演 | `cw-drama --backend mie-tela --segments` | 实验路线。INT8。用 drama 先提骨架。时间锚点之间可能出现额外动作，严格重演优先原生。 |

## 创建和迁移

```powershell
.\comfy.cmd draft ..\story.json 20s --backend mie-tela --encoder sakura --size 576x320
.\comfy.cmd draft ..\cast.json cw-character --backend mie-tela --segments --encoder sakura
.\comfy.cmd draft ..\motion.json motion-long --backend mie-tela --segments --ram 24
.\comfy.cmd draft ..\drama.json drama --backend mie-tela --segments --guides 32,72,107 --sound original
.\comfy.cmd adapt ..\native.json ..\new.json --segments --encoder sakura
.\comfy.cmd plan ..\new.json --preview
.\comfy.cmd plan ..\new.json --live --preview
```

草稿需按原配方填完输入、结构化 h3 和素材清单。`adapt` 只读原生计划，另存到新文件。`export cw-story 文件 --backend mie-tela` 导出带占位符的 API 图。其余三项导出时加 `--segments`。只传 `--backend mie-tela` 时，混合计划中的实验步骤保留原生，纯实验计划会提示开启选项。禁用插件用 `--native-only` 检查原生计划。

## 看懂实际接线

每段单独采样。Tail Pins 把上段末尾接到本段重复区，Frame Pins 将新引导图绑定到本段帧号，Join H3 Segments 保留前段并按 24 fps 同步去掉后段音画重叠。每段种子由首段种子加段序号得到。采样长度符合 17k+5，最后按可见时长裁切。

- `mie_tela.步骤.segments` 的 start、stop 给采样范围。visible_start、visible_stop 给最终保留区间。起点从 0 开始，终点不包含。marks 把全片帧号映射到段内帧号。审片用 timelines 中的保留区间，逐段检查接缝前后和动作落点。默认 20 秒剧情的保留区间为 0–123、124–242、243–361、362–479。
- 共用的提示按每段重新执行，`--preview` 下以 segment_prompts 为准。每段时码从该段采样起点重新计时。重叠前缀会裁掉，切点和对白应放在保留区内。预检把各段切点换算为全片帧号，见 timelines 各段的 cuts。动作 cues 仍用全片帧号。不要把全片多镜头的绝对时码照搬给每段。
- 姿态和重演可在对应步骤的 `tela.prompts` 中填字符串数组，一段一条动作正文。沿用结构化 `h3` 的主体、摘要、保留说明、画面风格和声音。原 `in.prompt1` 仍需填写并通过原生提示检查。先从预检读出段数。例如 124 帧骨架默认分两段，可填 `["[Shot 1] A medium shot follows the keeper looking up.", "[Shot 1] The camera holds as the keeper lowers her gaze."]`。
- 姿态按 17 帧块平均分配，每段裁取匹配的骨架，重叠 5 帧。原生两阶段控制按首阶段步数比例估算结束点。可用 `--control-end 0.75` 明确指定结束比例，或在该步写 `tela.control_end`。缺少原生全片联合精修。按原生 `--sound original` 整轨直通并分段引导，guide 只给声音参考，generate 重新生成。核对原音、口型和接缝。
- `--overlap-cap 5` 限制传入的尾帧数，裁切仍按全部重叠计算。`--hold 148` 在已有的第 148 帧引导点前后各重复两帧，不能跨越段边界或覆盖其他引导。可能出现硬切或短暂停顿。多步骤可给单步设置 `tela.hold`、`tela.overlap_cap`。
- 分段默认任务后释放模型。姿态和重演默认 RAM Budget 24 GB。`--ram 0` 由引擎自动调度，可改 `--ram 20`。预算与实际峰值不同。32 GB Windows 上 0.5.26 可能在读取骨架或解码时触发预留检查，24 GB 也可能失败。先查历史、日志和内存，再决定是否减少分辨率、缩短影片或改用原生。

## 方法边界

Segment Sampler V1 可通过 previous 继承音画潜变量，但当前插件拒绝历史与 Frame Pins 同用，也不接受 ControlNet。这里选用可保留关键帧和骨架的像素尾帧方案，生成音轨没有跨段潜变量历史。短片验证过 20 秒剧情和 12.25 秒角色，姿态和重演验证过 124 帧双段近景。长片、不同显卡及复杂对白仍需按项目复核。
