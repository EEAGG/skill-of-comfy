# krea-trio · Krea2 三图参考

按素材数选一到三图。建议依次交代主体、环境、材质风格。多图条件共同生效，提示须明确各图职责。

**依据**　历史产物 · 通过预检。来源 `video/FMfour/E8Guide0_00001_.png`。

[API 图](../../assets/krea-trio.json) · [索引](../index.md) · [组合](../compose.md) · [模型](../models.md)

用 `draft task.json krea-trio` 取空计划。in 填素材与提示，set 只填改动项。

输入　`image1` → 5.image · `image2` → 6.image · `image3` → 7.image · `prompt1` → 8.prompt

输出　`out1` ← 14 image


## 模型和采样

- 1 主模型 `krea2\Krea2RedMix3.0-ComfyUI-nvfp4.safetensors`
- 2 文本编码 `qwen3vl_4b_fp8_scaled.safetensors`
- 3 编解码 `qwen_image_vae.safetensors`
- 4 LoRA `krea2_style_reference.safetensors` × 0.88

建议起点　steps=8 · cfg=1.0 · sampler_name=euler · scheduler=simple · denoise=1.0

## 可覆盖字段

种子按计划自动派生，表内 seed 为模板占位值。以下建议用于调节，历史值不等于允许范围。

| set 键 | 基线 | 调整说明 |
|---|---|---|
| `4.strength_model` | 0.88 | 风格参考强度。0.88 起步，过度照搬参考时下调 0.05。 |
| `9.reference_latents_method` | "index_timestep_zero" | 参考潜变量的时间索引方式。沿用原图，避免破坏多图条件。 |
| `11.width` | 832 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `11.height` | 1056 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `11.max_shift` | 1.15 | Krea2 大画幅调度上界。改分辨率先匹配两处尺寸，保持此值。 |
| `11.base_shift` | 0.5 | Krea2 小画幅调度偏移基准。先保留默认，与 max_shift 成对使用。 |
| `12.width` | 832 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `12.height` | 1056 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `12.batch_size` | 1 | 图像批量固定 1，每个输出端交付一个文件。多版本分步骤生成。 |
| `13.steps` | 8 | 采样步数。Turbo 保持标定步数，无加速版从本图默认值开始。 |
| `13.cfg` | 1.0 | 提示引导系数。先用 1，偏题先改提示，过高时检查色块和轮廓。 |
| `13.seed` | 1008 | 实际采样种子。由计划 seed 派生，显式覆盖可固定此节点。 |
| `13.sampler_name` | "euler" | 采样器。图片用 euler，H3 视频用 res_multistep。避免同时换调度。 |
| `13.scheduler` | "simple" | 噪声调度。保留 simple 与当前采样器配对，变更后需独立评估。 |
| `13.denoise` | 1.0 | 去噪比例 0–1。新噪声起步保持 1，降低可能留下噪点。 |
