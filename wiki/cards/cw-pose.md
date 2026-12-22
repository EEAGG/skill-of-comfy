# cw-pose · 长视频动作控制

本机 0.49.2 实跑《窗边》原速 209 帧与慢动作 480 帧，480×608。

[方法与边界](../pose-long.md) · [节点图](../../assets/cw-pose.json)

video1 是 24 fps 骨架图视频，原片用 motion-long。image1 为首图，image2、3 是按左右排序的肖像。prompt1 描述全段动作。自动匹配帧数，输出新声音。

用 `draft take.json motion-long` 自动提取再生成，或 `draft take.json cw-pose` 复用骨架。两步方案中 p1.out1 是骨架，p2.out1 为成片。单步方案 p1.out1 即成片。

## 参考与模型

<Picture 1> 固定场景、构图与服装。<Picture 2>、<Picture 3> 分别给左、右角色身份。说明动作次序、景别和声音。首帧图应与骨架初始位置吻合。

- 1 CLIPLoader `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors`
- 2 VAELoader `minimax_h3_video_vae_int8_convrot.safetensors`
- 3 VAELoader `minimax_h3_audio_vae_fp32.safetensors`
- 4 UNETLoader `minimax_h3_ref2va_pruned_int8_convrot.safetensors`
- 29 ModelPatchLoader `minimax_h3_fun_controlnet_union_pruned_int8_convrot.safetensors`
- 5 LoraLoaderModelOnly `minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors` × 1.0

## 参数基线

4 步、simple、res_multistep、denoise 1。默认按实际输入计算时间轴，表内为 480 帧时的值。节点 30 与节点 40 从节点 5 分支，经 41 分配采样步数。44 接收 12 的第 0 个输出。

| set 键 | 默认 | 调整 |
|---|---|---|
| `7.width` | 480 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `7.height` | 608 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `7.length` | 481 | 由输入帧数自动计算。生成帧数。H3 按 17k+5 对齐。长镜头用 --seconds 同步裁帧和音轨。 |
| `7.ref_image_size` | match | 参考图缩放策略。match 以目标画布为基准，优先使输入比例一致。 |
| `8.scheduler` | simple | 噪声调度。保留 simple 与当前采样器配对，变更后需独立评估。 |
| `8.steps` | 4 | 采样步数。Turbo 保持标定步数，无加速版从本图默认值开始。 |
| `8.denoise` | 1.0 | 去噪比例 0–1。新噪声起步保持 1，降低可能留下噪点。 |
| `10.sampler_name` | res_multistep | 采样器。图片用 euler，H3 视频用 res_multistep。避免同时换调度。 |
| `11.noise_seed` | 1009 | 初始噪声种子。由计划 seed 派生，比较参数时固定。 |
| `16.format.codec.encoding.crf` | 14.0 | 视频编码质量。降低数字通常更清晰，文件更大。不会改善生成内容。 |
| `30.strength` | 0.85 | 姿态约束。偏离时每次加 0.05，僵硬时减 0.05。先在历史 0.70–0.85 附近调。 |
| `30.start_percent` | 0.0 | 控制起点，按采样进度 0–1。增大会放松早期构图约束。 |
| `30.end_percent` | 1.0 | 采样全程百分比。控制分支只执行前几步，保持 1。 |
| `5.strength_model` | 1.0 | 加速 LoRA 保持 1，与文件名指定步数配套。20 步版需移除并重接模型。 |
| `40.context_length` | 124 | 窗口帧数。124 是实跑基线，增大会提高峰值显存。按 17k+5 设置。 |
| `40.context_overlap` | 5 | 重叠帧数，17k+5 且小于窗口。增加会带来更多重复计算。 |
| `40.fuse_method` | pyramid | 窗口融合方式。保留实跑的 pyramid，换法需观察过渡区。 |
| `41.step` | 3 | 4 步采样中的分界。2+2 或 3+1，前段完整 ControlNet，余下由窗口接续，不重加噪声。 |
| `45.length` | 480 | 由输入帧数自动计算。连续保留的画面帧数。所有保留帧之和与音轨时长对齐。 |
| `46.duration` | 20.0 | 由输入帧数自动计算。音频时长，秒。与对应画面帧数 ÷ 24 对齐。 |
