# 参数、连线与易错点

[剧情工作流](drama.md) 用步骤级 guides 指定画面引导，sound 决定音轨，set 仅改采样和时间轴参数。

用 `show 模板名` 获取本图参数。不同图节点编号不同，set 只覆盖该图 params 中的键。

| 字段 | 作用及修改方法 |
|---|---|
| width、height | 先沿用成功图尺寸。H3 视频用 32 的倍数。改画幅时同步修改关键帧和所有视频段，注意预处理裁切。 |
| seed、noise_seed | 整数。draft 新建随机起点，同一计划可复现派生种子。改提示或模型后即使种子相同也不保证结果一致。 |
| steps、scheduler、sampler_name、cfg | 采样步数、噪声调度、采样器和引导强度。Turbo 与步数成套选用。视频 BasicGuider 分支没有 KSampler 的 CFG 字段。 |
| strength_model | LoRA 系数。区分加速适配器与微细节，不对所有适配器一起改强度。 |
| MiniMaxH3ImageToVideo.length | 按帧计。当前 H3 会向上对齐到 17k+5 帧，24 fps。124 帧约 5.167 秒。长镜头需要考虑资源和模型适用时长。 |
| ImageFromBatch | 输入叫 image。batch_index 从 0 起，length 是保留帧数。裁帧后同步设置 TrimAudioDuration 的 start_index 和 duration，单位为秒。 |
| MiniMaxH3AddGuide | frame_idx 是锚点帧索引。图像接 image、vae，音频接 audio、audio_vae。保留 positive 和 latent 的原接线。 |
| LoadImage、LoadVideo、LoadAudio | 输入分别为 image、file、audio。使用 stage 返回的共享 input 实际相对名。不能假设输出文件名或把 output 当 input。 |
| MiniMaxH3ContextWindows | 连续长视频默认使用 cw-*。节点 21 连接模型，节点 30–33 控制提示和总帧数。窗口、重叠与继承帧用 17k+5。见 [窗口设置](20s.md)。 |
| ConcatenateVideo | 仅已有视频剪辑或用户明确要求的独立片段。 从 videos.video0 连续编号，按时间顺序连接 VIDEO。四段用 join4。改段数时导出副本，增减 LoadVideo 和对应的输入键。统一帧率、尺寸与音轨。 |
| SaveVideo | 相对 filename_prefix 控制输出前缀。MP4 常用 format.codec=h264，format.codec.encoding=re-encode，format.codec.encoding.crf 为质量参数。数字越小通常越清晰，文件也会变大。 |

时长与引导点统一用 draft 的 --seconds 设置。例如 `draft shot.json cw-fl --seconds 10` 保留 240 帧并将尾图锚定到第 239 帧。
