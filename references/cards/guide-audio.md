# guide-audio · H3 首尾帧 + 中间图 + 音频 · 20 步

image1、2 为首尾，image3 为中间姿势。让 210.frame_idx 对准 audio1 的重拍，默认 36 帧。

**依据**　历史产物 · 适配后通过预检。来源 `video/Duohuan/Asset_C01_S03_00001_.mp4`。SelectCLIPDevice gpu:1 → default

[API 图](../../assets/guide-audio.json) · [索引](../index.md) · [组合](../compose.md) · [模型](../models.md)

用 `draft task.json guide-audio` 取空计划。in 填素材与提示，set 只填改动项。

输入　`prompt1` → 131.prompt · `audio1` → 205.audio · `image1` → 201.image · `image2` → 202.image · `image3` → 220.image

输出　`out1` ← 92 video


## 模型和采样

- 128 文本编码 `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors`
- 119 编解码 `minimax_h3_video_vae_int8_convrot.safetensors`
- 120 编解码 `minimax_h3_audio_vae_fp32.safetensors`
- 127 主模型 `minimax_h3_fl2va_pruned_int8_convrot.safetensors`
- 无 LoRA。

建议起点　scheduler=simple · steps=20 · denoise=1.0 · sampler_name=res_multistep

## 可覆盖字段

种子按计划自动派生，表内 seed 为模板占位值。以下建议用于调节，历史值不等于允许范围。

| set 键 | 基线 | 调整说明 |
|---|---|---|
| `92.format.codec.encoding.crf` | 14.0 | 视频编码质量。降低数字通常更清晰，文件更大。不会改善生成内容。 |
| `123.sampler_name` | "res_multistep" | 采样器。图片用 euler，H3 视频用 res_multistep。避免同时换调度。 |
| `124.scheduler` | "simple" | 噪声调度。保留 simple 与当前采样器配对，变更后需独立评估。 |
| `124.steps` | 20 | 采样步数。Turbo 保持标定步数，无加速版从本图默认值开始。 |
| `124.denoise` | 1.0 | 去噪比例 0–1。新噪声起步保持 1，降低可能留下噪点。 |
| `129.noise_seed` | 1007 | 初始噪声种子。由计划 seed 派生，比较参数时固定。 |
| `130.fps` | 24.0 | 输出帧率。H3 以 24 fps 设计，只改封装会改变速度和音画同步。 |
| `131.width` | 480 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `131.height` | 864 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `131.length` | 73 | 生成帧数。H3 按 17k+5 对齐。长镜头用 --seconds 同步裁帧和音轨。 |
| `206.frame_idx` | 0 | 音频引导起始帧。0 从片头开始，若共用首图锚点则保持 0。 |
| `210.frame_idx` | 36 | 图像锚点，从 0 开始。增加会推迟姿态，按时间递增。 |
