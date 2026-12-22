# pose-cast · 双人锁脸与肢体迁移 · 在线提取骨架

有动作原片和两张肖像时选用。image1 的站位与视频对齐，按画面左右分配肖像，固定机位。

image1 同构图首图，image2 与 image3 是按左右顺序的两张肖像。video1 是动作源。out1 正片，out2 骨架。 可选 motion_audio=false，忽略动作源声音。

**依据**　历史产物 · 适配后通过预检。来源 `video/Window2/R3_00001_.mp4`。 项目 `窗边/R3.api.json`。单卡实例自动放置文本编码器

[API 图](../../assets/pose-cast.json) · [索引](../index.md) · [组合](../compose.md) · [模型](../models.md)

用 `draft task.json pose-cast` 取空计划。in 填素材与提示，set 只填改动项。

输入　`image1` → 6.image · `prompt1` → 7.prompt · `video1` → 20.file · `image2` → 33.image · `image3` → 34.image

输出　`out1` ← 16 video · `out2` ← 28 video

[动作设置](../motion.md) · 统一 24 fps。可设 motion_audio=false 忽略原声引导。

- `--preset solo` `{"23.max_detections": 1}`
- `--preset footwork` `{"26.draw_feet": true, "26.draw_face": false}`
- `--preset body` `{"26.draw_face": false, "26.draw_hands": false, "26.draw_feet": false}`

## 模型和采样

- 1 文本编码 `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors`
- 2 编解码 `minimax_h3_video_vae_int8_convrot.safetensors`
- 3 编解码 `minimax_h3_audio_vae_fp32.safetensors`
- 4 主模型 `minimax_h3_ref2va_pruned_int8_convrot.safetensors`
- 22 人体检测 `rt_detr_v4-x-hgnet_fp16.safetensors`
- 24 关键点 `sdpose_wholebody_fp16.safetensors`
- 29 模型补丁 `minimax_h3_fun_controlnet_union_pruned_int8_convrot.safetensors`
- 无 LoRA。

建议起点　scheduler=simple · steps=20 · denoise=1.0 · sampler_name=res_multistep

## 可覆盖字段

种子按计划自动派生，表内 seed 为模板占位值。以下建议用于调节，历史值不等于允许范围。

| set 键 | 基线 | 调整说明 |
|---|---|---|
| `7.width` | 480 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `7.height` | 608 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `7.length` | 107 | 生成帧数。H3 按 17k+5 对齐。长镜头用 --seconds 同步裁帧和音轨。 |
| `7.ref_image_size` | "match" | 参考图缩放策略。match 以目标画布为基准，优先使输入比例一致。 |
| `8.scheduler` | "simple" | 噪声调度。保留 simple 与当前采样器配对，变更后需独立评估。 |
| `8.steps` | 20 | 采样步数。Turbo 保持标定步数，无加速版从本图默认值开始。 |
| `8.denoise` | 1.0 | 去噪比例 0–1。新噪声起步保持 1，降低可能留下噪点。 |
| `10.sampler_name` | "res_multistep" | 采样器。图片用 euler，H3 视频用 res_multistep。避免同时换调度。 |
| `11.noise_seed` | 1009 | 初始噪声种子。由计划 seed 派生，比较参数时固定。 |
| `16.format.codec.encoding.crf` | 14.0 | 视频编码质量。降低数字通常更清晰，文件更大。不会改善生成内容。 |
| `23.threshold` | 0.4 | 人物检测阈值 0–1。漏人小幅降低，误检则升高。与关键点阈值分开调。 |
| `23.max_detections` | 2 | 每帧人物检测上限。独舞 1，双人 2。无法保证跨帧身份跟踪。 |
| `25.batch_size` | 4 | 检测每批帧数。4 起步，显存紧张降至 2 或 1，不改变总帧数。 |
| `26.draw_body` | true | 绘制躯干与四肢。肢体迁移开启。 |
| `26.draw_hands` | true | 绘制手部关键点。近景开启，手太小或误检抖动时关闭。 |
| `26.draw_face` | true | 绘制脸部点。表情冲突或远景噪点多时关闭。 |
| `26.draw_feet` | false | 绘制脚部。足部完整入镜的舞步开启。 |
| `26.draw_head` | true | 绘制头部。转头动作保留。 |
| `26.stick_width` | 3 | 骨架线宽 px。远景太细可加 1，相邻手臂粘连时减 1。 |
| `26.face_point_size` | 2 | 面部点大小 px。小脸出现团块时减小。 |
| `26.score_threshold` | 0.3 | 关键点阈值 0–1。断点多时减 0.05，漂点多时加 0.05。 |
| `30.strength` | 0.7 | 姿态约束。偏离时每次加 0.05，僵硬时减 0.05。先在历史 0.70–0.85 附近调。 |
| `30.start_percent` | 0.0 | 控制起点，按采样进度 0–1。增大会放松早期构图约束。 |
| `30.end_percent` | 1.0 | 控制终点，须晚于起点。调低会较早放开细节，可能漂移。 |
| `32.frame_idx` | 0 | 音频引导起始帧。0 从片头开始，若共用首图锚点则保持 0。 |
