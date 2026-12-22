# pose-hd · H3 REF2VA 三参考图 + 动作与姿态视频

只有骨架用 pose-replay。还要原视频引导声音用 pose-hd，video1 取声、video2 给骨架。

video1 只取原声，video2 是骨架，image1 为首图，image2 和 image3 是肖像。没有声音输入时改用 pose-replay。

**依据**　历史产物 · 适配后通过预检。来源 `video/WindowHD/HD1_00001_.mp4`。 项目 `窗边/HD1.api.json、HD2.api.json`。SelectCLIPDevice gpu:1 → default

[API 图](../../assets/pose-hd.json) · [索引](../index.md) · [组合](../compose.md) · [模型](../models.md)

用 `draft task.json pose-hd` 取空计划。in 填素材与提示，set 只填改动项。

输入　`image1` → 6.image · `prompt1` → 7.prompt · `video1` → 20.file · `image2` → 33.image · `image3` → 34.image · `video2` → 35.file

输出　`out1` ← 16 video

[动作设置](../motion.md) · 统一 24 fps。

- `--preset base20` 先移除加速 LoRA 并重接，再应用 `{"30.strength": 0.7, "8.steps": 20}`

## 模型和采样

- 1 文本编码 `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors`
- 2 编解码 `minimax_h3_video_vae_int8_convrot.safetensors`
- 3 编解码 `minimax_h3_audio_vae_fp32.safetensors`
- 4 主模型 `minimax_h3_ref2va_pruned_int8_convrot.safetensors`
- 29 模型补丁 `minimax_h3_fun_controlnet_union_pruned_int8_convrot.safetensors`
- 5 LoRA `minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors` × 1.0

建议起点　scheduler=simple · steps=4 · denoise=1.0 · sampler_name=res_multistep

## 可覆盖字段

种子按计划自动派生，表内 seed 为模板占位值。以下建议用于调节，历史值不等于允许范围。

| set 键 | 基线 | 调整说明 |
|---|---|---|
| `5.strength_model` | 1.0 | 加速 LoRA 保持 1，与文件名指定步数配套。20 步版需移除并重接模型。 |
| `7.width` | 768 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `7.height` | 960 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `7.length` | 107 | 生成帧数。H3 按 17k+5 对齐。长镜头用 --seconds 同步裁帧和音轨。 |
| `7.ref_image_size` | "match" | 参考图缩放策略。match 以目标画布为基准，优先使输入比例一致。 |
| `8.scheduler` | "simple" | 噪声调度。保留 simple 与当前采样器配对，变更后需独立评估。 |
| `8.steps` | 4 | 采样步数。Turbo 保持标定步数，无加速版从本图默认值开始。 |
| `8.denoise` | 1.0 | 去噪比例 0–1。新噪声起步保持 1，降低可能留下噪点。 |
| `10.sampler_name` | "res_multistep" | 采样器。图片用 euler，H3 视频用 res_multistep。避免同时换调度。 |
| `11.noise_seed` | 1007 | 初始噪声种子。由计划 seed 派生，比较参数时固定。 |
| `15.fps` | 24.0 | 输出帧率。H3 以 24 fps 设计，只改封装会改变速度和音画同步。 |
| `16.format.codec.encoding.crf` | 14.0 | 视频编码质量。降低数字通常更清晰，文件更大。不会改善生成内容。 |
| `30.strength` | 0.85 | 姿态约束。偏离时每次加 0.05，僵硬时减 0.05。先在历史 0.70–0.85 附近调。 |
| `30.start_percent` | 0.0 | 控制起点，按采样进度 0–1。增大会放松早期构图约束。 |
| `30.end_percent` | 1.0 | 控制终点，须晚于起点。调低会较早放开细节，可能漂移。 |
| `32.frame_idx` | 0 | 音频引导起始帧。0 从片头开始，若共用首图锚点则保持 0。 |
| `37.width` | 768 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `37.height` | 960 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `37.upscale_method` | "bilinear" | 骨架插值。默认 bilinear，改变方法后检查细线。 |
| `37.crop` | "center" | 骨架裁切。center 可能裁掉边缘，先留足头脚空间。 |
