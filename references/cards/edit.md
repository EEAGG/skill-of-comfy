# edit · H3 参考图编辑 · Sakura + 微细节

image1 提供构图。先列保持不变的脸、机位及轮廓，再写一项改动。保持平面色块可选无微细节版本。

**依据**　历史产物 · 通过预检。来源 `H3_Anime_Dance/pose_00_00001_.png`。

[API 图](../../assets/edit.json) · [索引](../index.md) · [组合](../compose.md) · [模型](../models.md)

用 `draft task.json edit` 取空计划。in 填素材与提示，set 只填改动项。

输入　`prompt1` → 5.prompt · `image1` → 10.image

输出　`out1` ← 9 image


## 模型和采样

- 1 主模型 `minimax_h3_image_pruned_int8_convrot.safetensors`
- 2 文本编码 `qwen3vl_32b_minimax_h3_sakura_uncensored_nvfp4.safetensors`
- 3 编解码 `minimax_h3_image_vae_fp16.safetensors`
- 4 LoRA `AddMicroDetails_MiniMaxH3_v1.safetensors` × 0.8

建议起点　steps=6 · cfg=1.0 · sampler_name=euler · scheduler=simple · denoise=1.0

## 可覆盖字段

种子按计划自动派生，表内 seed 为模板占位值。以下建议用于调节，历史值不等于允许范围。

| set 键 | 基线 | 调整说明 |
|---|---|---|
| `4.strength_model` | 0.8 | 微细节强度。0.8 起步，皮肤或平涂纹理过重时减 0.1。 |
| `5.width` | 1536 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `5.height` | 864 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `7.seed` | 1003 | 实际采样种子。由计划 seed 派生，显式覆盖可固定此节点。 |
| `7.steps` | 6 | 采样步数。Turbo 保持标定步数，无加速版从本图默认值开始。 |
| `7.cfg` | 1.0 | 提示引导系数。先用 1，偏题先改提示，过高时检查色块和轮廓。 |
| `7.sampler_name` | "euler" | 采样器。图片用 euler，H3 视频用 res_multistep。避免同时换调度。 |
| `7.scheduler` | "simple" | 噪声调度。保留 simple 与当前采样器配对，变更后需独立评估。 |
| `7.denoise` | 1.0 | 去噪比例 0–1。新噪声起步保持 1，降低可能留下噪点。 |
