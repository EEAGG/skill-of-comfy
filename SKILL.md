---
name: comfyui-desktop
description: 用本机 ComfyUI Desktop 生图、改图、制作角色设定和多镜头视频，组合 H3、Krea2、ControlNet 工作流，检查成片、追踪反馈并修订。
---

# 按目标制作

用本文件同目录的 comfy.cmd。PowerShell 示例中的目录替换为本技能目录。

    & "<技能目录>\comfy.cmd" find 双人

多份外部素材先读 `wiki planning`。用 `inventory 素材.json 原始目录 --goal video`（图片用 image）收集完整输入。逐项查看后填写观察、角色、排除理由和场景约束。用 `routes 素材.json` 比较候选，再写 choice。不要先选模板再挑图。没有直接匹配时说明容量缺口，评估组合或自定义图。

已有任务先用 `report 任务.json` 恢复进度、验收缺项和反馈。收到修改意见先用 `feedback 任务.json --id 稳定编号 --check "验收条件"` 逐条登记，同一问题复用编号，有定位加 --at。再按 `wiki production` 选择 revise 或重新绑定后期文件。不要跳过反馈登记或将旧通过视为用户认可。

1. 用户指定模板时核对其适用性。用 `find 关键词` 和 `params 模板名` 看用途和调参。多步骤视频先读 `wiki production`。需拼接的独立片段按最终顺序加 --sequence，核对总时长和重叠。
2. `draft 任务.json 模板名 --inventory 素材.json` 创建计划。无清单时省略最后两个参数。按需读取 wiki，角色设定见 character，剧情见 drama，长动作见 pose-long，分窗见 20s，动作见 motion，美术见 styles，组合见 compose。
3. 外部素材先 `stage 文件路径`。填 in，按需用 set 覆盖参数，前序结果写 `@步骤ID.out1`。用 `plan 任务.json --preview` 核对绑定并解决 blocks_submit。background_alerts 仅供对照原图。要求执行时用 `plan 任务.json --submit`，超时用原计划 `--resume`，不要重复提交。
4. 视频验收先读 `wiki review`。经过拼接、修补、转码或混音时，最后用 `finalize 任务.json 实际成片.mp4` 绑定文件，后续 review 命令加 --final。对照创作意图、素材和播放结果判断转场和动作。视觉提示无需逐条消除，技术疑点见 unresolved。抽帧不能代替播放，频谱不能代替试听，缺少能力时保留待查。
5. 交付前用 report 核对最终文件、覆盖率和缺项。delivery_ready 为真才用 `review 任务.json --release --output 新成片.mp4` 导出，已绑定成片时加 --final。核对实际路径与摘要，按证据范围报告。实例异常见 `wiki instance`，不要自行改启动校验。

## 模型专用规则

仅当草稿含 `h3` 视频步骤时，写提示前先读 `wiki h3`。按实际分支和素材标签写动作，保留草稿中的结构化字段。多参考、分窗、交互或对白任务先用 `plan 任务.json --preview` 核对最终文本、引导点和警告。不要把窗口当成切镜。一次性动作和道具交接填 cues，用户要求和已知问题写进 checks，逐帧要求设 review 为 all。

success 只说明渲染完成。抽样不能声称逐帧通过。其他模型、单图、设定图、骨架提取和剪辑沿用各自配方。
