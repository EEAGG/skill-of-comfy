# duo · H3 双参考合图 · 身份与姿态分离

用 <Picture 1> 指定身份、体型和服装，用 <Picture 2> 指定姿势或背景。写清左右及遮挡顺序。

image1 定义身份与比例，image2 提供姿态或场景。提示明确 <Picture 1>、<Picture 2> 各自负责的部分。

**依据**　本机项目完成记录 · 通过预检。来源 `.work/ten-minutes/both.json`。

[API 图](../../assets/duo.json) · [索引](../index.md) · [组合](../compose.md) · [模型](../models.md)

用 `draft task.json duo` 取空计划。in 填素材与提示，set 只填改动项。

输入　`prompt1` → 5.prompt · `image1` → 21.image · `image2` → 22.image

输出　`out1` ← 9 image


## 模型和采样

- 1 主模型 `minimax_h3_image_pruned_int8_convrot.safetensors`
- 2 文本编码 `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors`
- 3 编解码 `minimax_h3_image_vae_fp16.safetensors`
- 无 LoRA。

建议起点　steps=6 · cfg=1 · sampler_name=euler · scheduler=simple · denoise=1

## 可覆盖字段

种子按计划自动派生，表内 seed 为模板占位值。以下建议用于调节，历史值不等于允许范围。

| set 键 | 基线 | 调整说明 |
|---|---|---|
| `5.width` | 2688 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `5.height` | 1536 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `7.seed` | 1009 | 实际采样种子。由计划 seed 派生，显式覆盖可固定此节点。 |
| `7.steps` | 6 | 采样步数。Turbo 保持标定步数，无加速版从本图默认值开始。 |
| `7.cfg` | 1 | 提示引导系数。先用 1，偏题先改提示，过高时检查色块和轮廓。 |
| `7.sampler_name` | "euler" | 采样器。图片用 euler，H3 视频用 res_multistep。避免同时换调度。 |
| `7.scheduler` | "simple" | 噪声调度。保留 simple 与当前采样器配对，变更后需独立评估。 |
| `7.denoise` | 1 | 去噪比例 0–1。新噪声起步保持 1，降低可能留下噪点。 |

[线稿上色](../coloring.md)中，图 1 提供线稿和机位，图 2 仅作配色参考。检查图 2 的物件和人物有无进入画面。
