# contact · 接触动作 · 六姿态与声音锚点

固定机位和接触物。首尾之外四图分配给接近、接触、受力、放开。音效时间随锚点同步设计。

image1 开始，image2 结束，image3–6 按顺序控制靠近、接触、受力、释放。audio1 引导节奏。

**依据**　历史产物 · 适配后通过预检。来源 `video/Five24/Chair_00001_.mp4`。 项目 `.work\five\Chair.json`。单卡实例自动放置文本编码器

[API 图](../../assets/contact.json) · [索引](../index.md) · [组合](../compose.md) · [模型](../models.md)

用 `draft task.json contact` 取空计划。in 填素材与提示，set 只填改动项。

输入　`image1` → 6.image · `prompt1` → 7.prompt · `image2` → 17.image · `image3` → 18.image · `image4` → 20.image · `image5` → 22.image · `image6` → 24.image · `audio1` → 30.audio

输出　`out1` ← 16 video


## 模型和采样

- 1 文本编码 `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors`
- 2 编解码 `minimax_h3_video_vae_int8_convrot.safetensors`
- 3 编解码 `minimax_h3_audio_vae_fp32.safetensors`
- 4 主模型 `minimax_h3_fl2va_pruned_int8_convrot.safetensors`
- 5 LoRA `minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors` × 1.0

建议起点　scheduler=simple · steps=8 · denoise=1.0 · sampler_name=res_multistep

## 可覆盖字段

种子按计划自动派生，表内 seed 为模板占位值。以下建议用于调节，历史值不等于允许范围。

| set 键 | 基线 | 调整说明 |
|---|---|---|
| `5.strength_model` | 1.0 | 加速 LoRA 保持 1，与文件名指定步数配套。20 步版需移除并重接模型。 |
| `7.width` | 768 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `7.height` | 960 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `7.length` | 158 | 生成帧数。H3 按 17k+5 对齐。长镜头用 --seconds 同步裁帧和音轨。 |
| `8.scheduler` | "simple" | 噪声调度。保留 simple 与当前采样器配对，变更后需独立评估。 |
| `8.steps` | 8 | 采样步数。Turbo 保持标定步数，无加速版从本图默认值开始。 |
| `8.denoise` | 1.0 | 去噪比例 0–1。新噪声起步保持 1，降低可能留下噪点。 |
| `10.sampler_name` | "res_multistep" | 采样器。图片用 euler，H3 视频用 res_multistep。避免同时换调度。 |
| `11.noise_seed` | 1009 | 初始噪声种子。由计划 seed 派生，比较参数时固定。 |
| `16.format.codec.encoding.crf` | 14.0 | 视频编码质量。降低数字通常更清晰，文件更大。不会改善生成内容。 |
| `19.frame_idx` | 34 | 图像锚点，从 0 开始。增加会推迟姿态，按时间递增。 |
| `21.frame_idx` | 66 | 图像锚点，从 0 开始。增加会推迟姿态，按时间递增。 |
| `23.frame_idx` | 92 | 图像锚点，从 0 开始。增加会推迟姿态，按时间递增。 |
| `25.frame_idx` | 136 | 图像锚点，从 0 开始。增加会推迟姿态，按时间递增。 |
| `31.frame_idx` | 0 | 音频引导起始帧。0 从片头开始，若共用首图锚点则保持 0。 |
