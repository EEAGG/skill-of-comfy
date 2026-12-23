# cw-story · H3 长视频 · 五图四提示 Context Windows 分镜

先读 [H3 写作规范](../h3.md)。只有首图可用 `<Picture 1>` 引用，其余四幅走时间轴引导。用 `plan film.json --preview` 看每条提示覆盖的窗口和关键帧。不要把总时长等分成四个提示区间。

五图分四段提示用 cw-story，共用一条提示用 cw-keys。首尾图、单图、纯文字各用 cw-fl、cw-i2v、cw-t2v。时长走 --seconds。

image1–5 顺序对应首帧、三个中间动作和末帧，prompt1–4 为四段连续运动。时长用 draft --seconds。默认 20 秒 1024×576，24 fps。

**依据**　此前实跑 · 20 秒成片。来源 `DSH/H3_CW_test/cw20_00001_.mp4`。

[API 图](../../assets/cw-story.json) · [索引](../index.md) · [组合](../compose.md) · [模型](../models.md)

用 `draft task.json cw-story` 取空计划。in 填素材与提示，set 只填改动项。

输入　`image1` → 19.image · `image2` → 20.image · `image3` → 22.image · `image4` → 23.image · `image5` → 24.image · `prompt1` → 30.prompt · `prompt2` → 31.prompt · `prompt3` → 32.prompt · `prompt4` → 33.prompt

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
| `8.scheduler` | "simple" | 噪声调度。保留 simple 与当前采样器配对，变更后需独立评估。 |
| `8.steps` | 8 | 采样步数。Turbo 保持标定步数，无加速版从本图默认值开始。 |
| `8.denoise` | 1.0 | 去噪比例 0–1。新噪声起步保持 1，降低可能留下噪点。 |
| `10.sampler_name` | "res_multistep" | 采样器。图片用 euler，H3 视频用 res_multistep。避免同时换调度。 |
| `11.noise_seed` | 1009 | 初始噪声种子。由计划 seed 派生，比较参数时固定。 |
| `15.length` | 480 | 连续保留的画面帧数。所有保留帧之和与音轨时长对齐。 |
| `15.batch_index` | 0 | 首个保留帧，从 0 开始。与取帧数之和不能超过源长。 |
| `16.duration` | 20.0 | 音频时长，秒。与对应画面帧数 ÷ 24 对齐。 |
| `16.start_index` | 0.0 | 取声起点，秒。增加向后取，检查结尾不越界。 |
| `18.format.codec.encoding.crf` | 10.0 | 视频编码质量。降低数字通常更清晰，文件更大。不会改善生成内容。 |
| `21.context_length` | 124 | 窗口帧数。124 是实跑基线，增大会提高峰值显存。按 17k+5 设置。 |
| `21.context_overlap` | 5 | 重叠帧数，17k+5 且小于窗口。增加会带来更多重复计算。 |
| `21.fuse_method` | "pyramid" | 窗口融合方式。保留实跑的 pyramid，换法需观察过渡区。 |
| `21.sequential_steps` | 6 | 顺序采样步数。余下步数联合处理，不能大于总步数。 |
| `21.carry_frames` | 5 | 继承帧数。按 17k+5，保持 5 起步。增加时留意动作拖滞。 |
| `30.width` | 1024 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `30.height` | 576 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `30.length` | 481 | 生成帧数。H3 按 17k+5 对齐。长镜头用 --seconds 同步裁帧和音轨。 |
| `31.width` | 1024 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `31.height` | 576 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `31.length` | 481 | 生成帧数。H3 按 17k+5 对齐。长镜头用 --seconds 同步裁帧和音轨。 |
| `32.width` | 1024 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `32.height` | 576 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `32.length` | 481 | 生成帧数。H3 按 17k+5 对齐。长镜头用 --seconds 同步裁帧和音轨。 |
| `33.width` | 1024 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `33.height` | 576 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `33.length` | 481 | 生成帧数。H3 按 17k+5 对齐。长镜头用 --seconds 同步裁帧和音轨。 |
| `50.frame_idx` | 120 | 图像锚点，从 0 开始。增加会推迟姿态，按时间递增。 |
| `51.frame_idx` | 240 | 图像锚点，从 0 开始。增加会推迟姿态，按时间递增。 |
| `52.frame_idx` | 360 | 图像锚点，从 0 开始。增加会推迟姿态，按时间递增。 |
| `53.frame_idx` | 479 | 图像锚点，从 0 开始。增加会推迟姿态，按时间递增。 |
