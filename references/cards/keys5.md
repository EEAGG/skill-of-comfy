# keys5 · H3 五关键帧 · 参考链

从文字创建五图用 keys5，已有 image1 续两图用 extend2。各 prompt 按时间顺序描述定格，锁定服饰、画幅和地平线。

五条提示分别描述五个姿态。共用加载器，保留图内参考连线。

**依据**　历史产物 · 通过预检。来源 `H3_Ballet2/key_00_00001_.png`。

[API 图](../../assets/keys5.json) · [索引](../index.md) · [组合](../compose.md) · [模型](../models.md)

用 `draft task.json keys5` 取空计划。in 填素材与提示，set 只填改动项。

输入　`prompt1` → 5.prompt · `prompt2` → 10.prompt · `prompt3` → 15.prompt · `prompt4` → 20.prompt · `prompt5` → 25.prompt

输出　`out1` ← 9 image · `out2` ← 14 image · `out3` ← 19 image · `out4` ← 24 image · `out5` ← 29 image


## 模型和采样

- 1 主模型 `minimax_h3_image_pruned_int8_convrot.safetensors`
- 2 文本编码 `qwen3vl_32b_minimax_h3_sakura_uncensored_nvfp4.safetensors`
- 3 编解码 `minimax_h3_image_vae_fp16.safetensors`
- 4 LoRA `AddMicroDetails_MiniMaxH3_v1.safetensors` × 0.8

建议起点　steps=6 · cfg=1.0 · sampler_name=euler · scheduler=simple · denoise=1.0

## 可覆盖字段

种子按计划自动派生，表内 seed 为模板占位值。以下建议用于调节，历史值不等于允许范围。

| set 键 | 基线 | 调整说明 |
|---|---|---|
| `4.strength_model` | 0.8 | 微细节强度。0.8 起步，皮肤或平涂纹理过重时减 0.1。 |
| `5.width` | 1536 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `5.height` | 864 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `7.seed` | 1003 | 实际采样种子。由计划 seed 派生，显式覆盖可固定此节点。 |
| `7.steps` | 6 | 采样步数。Turbo 保持标定步数，无加速版从本图默认值开始。 |
| `7.cfg` | 1.0 | 提示引导系数。先用 1，偏题先改提示，过高时检查色块和轮廓。 |
| `7.sampler_name` | "euler" | 采样器。图片用 euler，H3 视频用 res_multistep。避免同时换调度。 |
| `7.scheduler` | "simple" | 噪声调度。保留 simple 与当前采样器配对，变更后需独立评估。 |
| `7.denoise` | 1.0 | 去噪比例 0–1。新噪声起步保持 1，降低可能留下噪点。 |
| `10.width` | 1536 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `10.height` | 864 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `12.seed` | 1011 | 实际采样种子。由计划 seed 派生，显式覆盖可固定此节点。 |
| `12.steps` | 6 | 采样步数。Turbo 保持标定步数，无加速版从本图默认值开始。 |
| `12.cfg` | 1.0 | 提示引导系数。先用 1，偏题先改提示，过高时检查色块和轮廓。 |
| `12.sampler_name` | "euler" | 采样器。图片用 euler，H3 视频用 res_multistep。避免同时换调度。 |
| `12.scheduler` | "simple" | 噪声调度。保留 simple 与当前采样器配对，变更后需独立评估。 |
| `12.denoise` | 1.0 | 去噪比例 0–1。新噪声起步保持 1，降低可能留下噪点。 |
| `15.width` | 1536 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `15.height` | 864 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `17.seed` | 1019 | 实际采样种子。由计划 seed 派生，显式覆盖可固定此节点。 |
| `17.steps` | 6 | 采样步数。Turbo 保持标定步数，无加速版从本图默认值开始。 |
| `17.cfg` | 1.0 | 提示引导系数。先用 1，偏题先改提示，过高时检查色块和轮廓。 |
| `17.sampler_name` | "euler" | 采样器。图片用 euler，H3 视频用 res_multistep。避免同时换调度。 |
| `17.scheduler` | "simple" | 噪声调度。保留 simple 与当前采样器配对，变更后需独立评估。 |
| `17.denoise` | 1.0 | 去噪比例 0–1。新噪声起步保持 1，降低可能留下噪点。 |
| `20.width` | 1536 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `20.height` | 864 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `22.seed` | 1027 | 实际采样种子。由计划 seed 派生，显式覆盖可固定此节点。 |
| `22.steps` | 6 | 采样步数。Turbo 保持标定步数，无加速版从本图默认值开始。 |
| `22.cfg` | 1.0 | 提示引导系数。先用 1，偏题先改提示，过高时检查色块和轮廓。 |
| `22.sampler_name` | "euler" | 采样器。图片用 euler，H3 视频用 res_multistep。避免同时换调度。 |
| `22.scheduler` | "simple" | 噪声调度。保留 simple 与当前采样器配对，变更后需独立评估。 |
| `22.denoise` | 1.0 | 去噪比例 0–1。新噪声起步保持 1，降低可能留下噪点。 |
| `25.width` | 1536 | 画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。 |
| `25.height` | 864 | 画布高度 px。保持参考构图比例，面积增加会提高显存需求。 |
| `27.seed` | 1035 | 实际采样种子。由计划 seed 派生，显式覆盖可固定此节点。 |
| `27.steps` | 6 | 采样步数。Turbo 保持标定步数，无加速版从本图默认值开始。 |
| `27.cfg` | 1.0 | 提示引导系数。先用 1，偏题先改提示，过高时检查色块和轮廓。 |
| `27.sampler_name` | "euler" | 采样器。图片用 euler，H3 视频用 res_multistep。避免同时换调度。 |
| `27.scheduler` | "simple" | 噪声调度。保留 simple 与当前采样器配对，变更后需独立评估。 |
| `27.denoise` | 1.0 | 去噪比例 0–1。新噪声起步保持 1，降低可能留下噪点。 |
