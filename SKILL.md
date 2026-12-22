---
name: comfyui-desktop
description: 用本机 ComfyUI Desktop 生图、改图、制作长短视频、用 ControlNet 迁移动作、剪辑配音及组合 H3、Krea2 工作流。
---

# 按目标制作

用本文件同目录的 comfy.cmd。PowerShell 示例中的目录替换为本技能目录。

    & "<技能目录>\comfy.cmd" find 双人

1. 明确模板时直接创作。否则用 `find 关键词` 选用途，`params 模板名` 看单张配方和调参。沿用配套模型，无需扫库、试跑或重复预检。
2. `draft 任务.json 模板名` 创建计划。有动作参考的多镜头剧情、道具特写或对白用 `drama`，已有骨架用 `cw-drama`，见 `wiki drama`。普通长动作原片用 `motion-long`，已有长骨架用 `cw-pose`，见 `wiki pose-long`。其他连续长镜头优先 H3 Context Windows，五图四动作用 `draft 任务.json 20s`，其他时长见 `wiki 20s`。动作见 `wiki motion`，美术见 `wiki styles`，自定义组合见 `wiki compose`。仅按需读取。
3. 外部素材先 `stage 文件路径`。填 in，按需用 set 覆盖参数，前序结果写 `@步骤ID.out1`。只设计用 `plan 任务.json`。要求执行时直接 `plan 任务.json --submit`，等待完成。超时用原计划 `--resume`，不要重复提交。
4. 验收画面、音轨和时长，交付实际文件，说明偏差。遇错只查报告的字段。实例异常见 `wiki instance`。
