# join4 · 仅旧任务兼容 · 四段视频拼接 · H264

仅复现旧任务。

**依据**　历史产物 · 通过预检。来源 `H3_Ballet2/ballet_final_20s_00001_.mp4`。

[API 图](../../assets/join4.json) · [索引](../index.md) · [组合](../compose.md) · [模型](../models.md)

用 `draft task.json join4` 取空计划。in 填素材与提示，set 只填改动项。

输入　`video1` → 1.file · `video2` → 2.file · `video3` → 3.file · `video4` → 4.file

输出　`out1` ← 6 video


## 模型和采样

直接处理已有素材，无扩散模型和采样。

## 可覆盖字段

种子按计划自动派生，表内 seed 为模板占位值。以下建议用于调节，历史值不等于允许范围。

| set 键 | 基线 | 调整说明 |
|---|---|---|
| `6.format.codec.encoding.crf` | 10.0 | 视频编码质量。降低数字通常更清晰，文件更大。不会改善生成内容。 |
