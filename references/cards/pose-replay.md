# pose-replay · 无声骨架重演 · 三图与预制动作

只有骨架用 pose-replay。还要原视频引导声音用 pose-hd，video1 取声、video2 给骨架。

image1 是构图首图，image2、3 为身份参考。video1 只读骨架，模型生成新声音。

**依据**　衍生图 · 通过预检，未独立采样。来源 `video/WindowHD/HD2_00001_.mp4`。移除独立音源，保留无加速 20 步 单卡实例自动放置文本编码器

[API 图](../../assets/pose-replay.json) · [索引](../index.md) · [组合](../compose.md) · [模型](../models.md)

用 `draft task.json pose-replay` 取空计划。in 填素材与提示，set 只填改动项。

输入　`image1` → 6.image · `prompt1` → 7.prompt · `image2` → 33.image · `image3` → 34.image · `video1` → 35.file

输出　`out1` ← 16 video

[动作设置](../motion.md) · 统一 24 fps。


## 模型和采样

- 1 文本编码 `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors`
- 2 编解码 `minimax_h3_video_vae_int8_convrot.safetensors`
- 3 编解码 `minimax_h3_audio_vae_fp32.safetensors`
- 4 主模型 `minimax_h3_ref2va_pruned_int8_convrot.safetensors`
- 29 模型补丁 `minimax_h3_fun_controlnet_union_pruned_int8_convrot.safetensors`
- 无 LoRA。

建议起点　scheduler=simple · steps=20 · denoise=1.0 · sampler_name=res_multistep

## 可覆盖字段

种子按计划自动派生，表内 seed 为模板占位值。以下建议用于调节，历史值不等于允许范围。

| set 键 | 基线 | 调整说明 |
|---|---|---|
| `7.width` | 768 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `7.height` | 960 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `7.length` | 107 | 生成帧数。H3 按 17k+5 对齐。长镜头用 --seconds 同步裁帧和音轨。 |
| `7.ref_image_size` | "match" | 参考图缩放策略。match 以目标画布为基准，优先使输入比例一致。 |
| `8.scheduler` | "simple" | 噪声调度。保留 simple 与当前采样器配对，变更后需独立评估。 |
| `8.steps` | 20 | 采样步数。Turbo 保持标定步数，无加速版从本图默认值开始。 |
| `8.denoise` | 1.0 | 去噪比例 0–1。新噪声起步保持 1，降低可能留下噪点。 |
| `10.sampler_name` | "res_multistep" | 采样器。图片用 euler，H3 视频用 res_multistep。避免同时换调度。 |
| `11.noise_seed` | 1009 | 初始噪声种子。由计划 seed 派生，比较参数时固定。 |
| `16.format.codec.encoding.crf` | 14.0 | 视频编码质量。降低数字通常更清晰，文件更大。不会改善生成内容。 |
| `30.strength` | 0.7 | 姿态约束。偏离时每次加 0.05，僵硬时减 0.05。先在历史 0.70–0.85 附近调。 |
| `30.start_percent` | 0.0 | 控制起点，按采样进度 0–1。增大会放松早期构图约束。 |
| `30.end_percent` | 1.0 | 控制终点，须晚于起点。调低会较早放开细节，可能漂移。 |
| `32.frame_idx` | 0 | 图像锚点，从 0 开始。增加会推迟姿态，按时间递增。 |
| `37.upscale_method` | "bilinear" | 骨架插值。默认 bilinear，改变方法后检查细线。 |
| `37.width` | 768 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `37.height` | 960 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `37.crop` | "center" | 骨架裁切。center 可能裁掉边缘，先留足头脚空间。 |
