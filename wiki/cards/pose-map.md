# pose-map · 骨架提取 · RT-DETR 与 SDPose

仅提取 video1 的人体骨架。相同动作跨造型使用时保存一次，后续不再检测。

输入 video1，out1 仅为无声骨架视频，供后续复用。

**依据**　本轮实跑 · 107 帧骨架。来源 `窗边/R1.api.json`。独立抽取检测、绘制和保存分支

[API 图](../../assets/pose-map.json) · [索引](../index.md) · [组合](../compose.md) · [模型](../models.md)

用 `draft task.json pose-map` 取空计划。in 填素材与提示，set 只填改动项。

输入　`video1` → 20.file

输出　`out1` ← 28 video

[动作设置](../motion.md) · 统一 24 fps。

- `--preset solo` `{"23.max_detections": 1}`
- `--preset footwork` `{"26.draw_feet": true, "26.draw_face": false}`
- `--preset body` `{"26.draw_face": false, "26.draw_hands": false, "26.draw_feet": false}`

## 模型和采样

- 22 人体检测 `rt_detr_v4-x-hgnet_fp16.safetensors`
- 24 关键点 `sdpose_wholebody_fp16.safetensors`
- 无 LoRA。

## 可覆盖字段

种子按计划自动派生，表内 seed 为模板占位值。以下建议用于调节，历史值不等于允许范围。

| set 键 | 基线 | 调整说明 |
|---|---|---|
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
