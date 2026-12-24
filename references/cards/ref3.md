# ref3 · 三图自由参考

三个输入按实际顺序说明来源，允许一图多主体。切点来自叙事设计，与图片数量无关。

基于 identity 的 INT8 工作流调整编码器输入。已在本机 H3-Dual 核对原生节点与参数，未试渲染本模板。见[分镜与站位](../board.md)。

[API 图](../../assets/ref3.json) · [索引](../index.md) · [组合](../compose.md) · [模型](../models.md)

用 `draft task.json ref3` 取空计划。in 填素材与提示，set 只填改动项。

输入　`prompt1` → 7.prompt · `image1` → 6.image · `image2` → 17.image · `image3` → 18.image

输出　`out1` ← 16 video


## 模型和采样

- 1 文本编码 `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors`
- 2 编解码 `minimax_h3_video_vae_int8_convrot.safetensors`
- 3 编解码 `minimax_h3_audio_vae_fp32.safetensors`
- 4 主模型 `minimax_h3_ref2va_pruned_int8_convrot.safetensors`
- 5 LoRA `minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors` × 1.0

建议起点　scheduler=simple · steps=4 · denoise=1.0 · sampler_name=res_multistep

## 可覆盖字段

种子按计划自动派生，表内 seed 为模板占位值。以下建议用于调节，历史值不等于允许范围。

| set 键 | 基线 | 调整说明 |
|---|---|---|
| `5.strength_model` | 1.0 | 加速 LoRA 保持 1，与文件名指定步数配套。20 步版需移除并重接模型。 |
| `7.width` | 576 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `7.height` | 320 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `7.length` | 243 | 生成帧数。H3 按 17k+5 对齐。长镜头用 --seconds 同步裁帧和音轨。 |
| `7.ref_image_size` | "match" | 参考图缩放策略。match 以目标画布为基准，优先使输入比例一致。 |
| `8.scheduler` | "simple" | 噪声调度。保留 simple 与当前采样器配对，变更后需独立评估。 |
| `8.steps` | 4 | 采样步数。Turbo 保持标定步数，无加速版从本图默认值开始。 |
| `8.denoise` | 1.0 | 去噪比例 0–1。新噪声起步保持 1，降低可能留下噪点。 |
| `10.sampler_name` | "res_multistep" | 采样器。图片用 euler，H3 视频用 res_multistep。避免同时换调度。 |
| `11.noise_seed` | 1009 | 初始噪声种子。由计划 seed 派生，比较参数时固定。 |
| `16.format.codec.encoding.crf` | 14.0 | 视频编码质量。降低数字通常更清晰，文件更大。不会改善生成内容。 |
