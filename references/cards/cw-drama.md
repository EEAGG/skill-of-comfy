# cw-drama · 多镜头剧情重演

[按场景选择关键帧、动作、道具和对白](../drama.md) · [C 版 API 图](../../assets/cw-drama.json) · [组合](../compose.md)

适用于已有动作原片或整段姿态视频的剧情。原片用 `draft take.json drama`，已提取骨架用 `draft take.json cw-drama`。原片可追加 `--source "source.mp4" --guides "48,96,150"` 暂存并取图。默认保留外部整轨。未给 --guides 时自行填写引导列表。避免将原片文件直接填入生成步骤的 video1。

| 字段 | 如何填 |
|---|---|
| in.video1 | 24 fps 骨架，至少 108 帧。两步计划自动引用 @p1.out1。 |
| in.image1 | 开场构图、机位和人物站位，自动在第 0 帧引导。 |
| in.image2、in.image3 | 按编号绑定角色肖像。单人删 image3，无额外肖像再删 image2。不要留空值。 |
| in.prompt1 | 按顺序说明人物编号、道具状态、动作方向、对白归属、反应和转场。 |
| guides | 至少一条 `{"frame":72,"image":"insert.png","note":"道具静止"}`。从第 1 帧起严格递增，不能超过交付末帧。note 不进入提示。 |
| sound、in.audio1 | original 用整轨引导并回贴。guide 仅用整轨引导。generate 删除 audio1，声音全新生成。 |
| out1 | 单条带音轨视频。drama 的 p1.out1 为可复用骨架，p2.out1 为成片。 |

## 模型与连线

实跑基线为《夺还》C 版，原速 449 帧，首图另加九图，原声引导并回贴。以下为本机加载名。

- 文本编码 `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors`
- 视频 VAE `minimax_h3_video_vae_int8_convrot.safetensors`
- 音频 VAE `minimax_h3_audio_vae_fp32.safetensors`
- 主模型 `minimax_h3_ref2va_pruned_int8_convrot.safetensors`
- 姿态控制 `minimax_h3_fun_controlnet_union_pruned_int8_convrot.safetensors`
- 加速 LoRA × 1.0 `minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors`

采样保持 simple、res_multistep、denoise 1。模型 5 分别接 30 和 40。12 在整段上施加姿态，44 用余下的 sigmas 无新增噪声地完成窗口细化。9、43 共用整条引导链。音频从第 0 帧引导。根据 24 fps 骨架自动计算最终帧数，108–209 帧默认 2+2，较长用 3+1。超出实测时长和面积时前段显存开销会继续增大。

使用 `export cw-drama 文件.json` 得到九图原声版的静态图，image4–12 即九个引导槽，按正条件连线顺序读取。常规生成用计划的 guides 增减，脚本自动重连，不需要手改图。set 不接受动态引导节点编号。

## 可覆盖参数

| set 键 | C 版基线 | 调整说明 |
|---|---|---|
| `7.width` | 384 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `7.height` | 672 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `7.length` | 464 | 随骨架自动对齐和裁切。一般不填。 |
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
| `45.length` | 449 | 随骨架自动对齐和裁切。一般不填。 |
| `46.duration` | 449 / 24 秒 | 随骨架自动对齐和裁切。一般不填。 |
