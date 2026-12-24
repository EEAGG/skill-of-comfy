# krea · Krea2 文生图

先指定景别、消失点与主光方向，再写人物或产品材质。原型竖构图，转横向须同时调整两处画布。

**依据**　历史产物 · 通过预检。来源 `video/FM1_new/S0_00001_.png`。

[API 图](../../assets/krea.json) · [索引](../index.md) · [组合](../compose.md) · [模型](../models.md)

用 `draft task.json krea` 取空计划。in 填素材与提示，set 只填改动项。

输入　`prompt1` → 4.text

输出　`out1` ← 10 image


## 模型和采样

- 1 主模型 `krea2\Krea2RedMix3.0-ComfyUI-nvfp4.safetensors`
- 2 文本编码 `qwen3vl_4b_fp8_scaled.safetensors`
- 3 编解码 `qwen_image_vae.safetensors`
- 无 LoRA。

建议起点　steps=8 · cfg=1.0 · sampler_name=euler · scheduler=simple · denoise=1.0

## 可覆盖字段

种子按计划自动派生，表内 seed 为模板占位值。以下建议用于调节，历史值不等于允许范围。

| set 键 | 基线 | 调整说明 |
|---|---|---|
| `6.width` | 896 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `6.height` | 1152 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `6.max_shift` | 1.15 | Krea2 大画幅调度上界。改分辨率先匹配两处尺寸，保持此值。 |
| `6.base_shift` | 0.5 | Krea2 小画幅调度偏移基准。先保留默认，与 max_shift 成对使用。 |
| `7.width` | 896 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `7.height` | 1152 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `7.batch_size` | 1 | 图像批量固定 1，每个输出端交付一个文件。多版本分步骤生成。 |
| `8.steps` | 8 | 采样步数。Turbo 保持标定步数，无加速版从本图默认值开始。 |
| `8.cfg` | 1.0 | 提示引导系数。先用 1，偏题先改提示，过高时检查色块和轮廓。 |
| `8.seed` | 1006 | 实际采样种子。由计划 seed 派生，显式覆盖可固定此节点。 |
| `8.sampler_name` | "euler" | 采样器。图片用 euler，H3 视频用 res_multistep。避免同时换调度。 |
| `8.scheduler` | "simple" | 噪声调度。保留 simple 与当前采样器配对，变更后需独立评估。 |
| `8.denoise` | 1.0 | 去噪比例 0–1。新噪声起步保持 1，降低可能留下噪点。 |
