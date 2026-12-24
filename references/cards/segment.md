# segment · 仅旧任务兼容 · H3 首尾帧 · 123 帧分段

仅复现旧任务。

首图 image1，尾图 image2。124 帧裁到 123 帧，音频 5.125 秒。

**依据**　历史产物 · 通过预检。来源 `H3_Ballet2_Seg01_00001_.mp4`。

[API 图](../../assets/segment.json) · [索引](../index.md) · [组合](../compose.md) · [模型](../models.md)

用 `draft task.json segment` 取空计划。in 填素材与提示，set 只填改动项。

输入　`prompt1` → 7.prompt · `image1` → 19.image · `image2` → 20.image

输出　`out1` ← 18 video


## 模型和采样

- 1 文本编码 `qwen3vl_32b_minimax_h3_sakura_uncensored_nvfp4.safetensors`
- 2 编解码 `minimax_h3_video_vae_int8_convrot.safetensors`
- 3 编解码 `minimax_h3_audio_vae_fp32.safetensors`
- 4 主模型 `minimax_h3_fl2va_pruned_int8_convrot.safetensors`
- 5 LoRA `minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors` × 1.0
- 6 LoRA `AddMicroDetails_MiniMaxH3_v1.safetensors` × 0.8

建议起点　scheduler=simple · steps=8 · denoise=1.0 · sampler_name=res_multistep

## 可覆盖字段

种子按计划自动派生，表内 seed 为模板占位值。以下建议用于调节，历史值不等于允许范围。

| set 键 | 基线 | 调整说明 |
|---|---|---|
| `5.strength_model` | 1.0 | 加速 LoRA 保持 1，与文件名指定步数配套。20 步版需移除并重接模型。 |
| `6.strength_model` | 0.8 | 微细节强度。0.8 起步，皮肤或平涂纹理过重时减 0.1。 |
| `7.width` | 1536 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `7.height` | 864 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `7.length` | 124 | 生成帧数。H3 按 17k+5 对齐。长镜头用 --seconds 同步裁帧和音轨。 |
| `8.scheduler` | "simple" | 噪声调度。保留 simple 与当前采样器配对，变更后需独立评估。 |
| `8.steps` | 8 | 采样步数。Turbo 保持标定步数，无加速版从本图默认值开始。 |
| `8.denoise` | 1.0 | 去噪比例 0–1。新噪声起步保持 1，降低可能留下噪点。 |
| `10.sampler_name` | "res_multistep" | 采样器。图片用 euler，H3 视频用 res_multistep。避免同时换调度。 |
| `11.noise_seed` | 1009 | 初始噪声种子。由计划 seed 派生，比较参数时固定。 |
| `15.batch_index` | 0 | 首个保留帧，从 0 开始。与取帧数之和不能超过源长。 |
| `15.length` | 123 | 连续保留的画面帧数。所有保留帧之和与音轨时长对齐。 |
| `16.start_index` | 0.0 | 取声起点，秒。增加向后取，检查结尾不越界。 |
| `16.duration` | 5.125 | 音频时长，秒。与对应画面帧数 ÷ 24 对齐。 |
| `17.fps` | 24.0 | 输出帧率。H3 以 24 fps 设计，只改封装会改变速度和音画同步。 |
| `18.format.codec.encoding.crf` | 10.0 | 视频编码质量。降低数字通常更清晰，文件更大。不会改善生成内容。 |
