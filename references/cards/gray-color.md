# gray-color · 沿用灰度稿明暗，借用彩稿颜色

用于同构图的灰度原稿与着色结果。先读[灰度稿上色](../grayscale.md)，只有原稿时先用 [edit-awq](edit-awq.md) 试色。不同姿势的设定图可以给 [duo](duo.md) 作参考，不能直接拿来逐像素供色。

`image1` 放灰度原稿，`image2` 放已对齐的彩稿，均为不透明静帧，按 reference 登记。`out1` 输出一张 RGB PNG。无模型、无采样。预检检查同尺寸和透明度，须另核对色块是否对位。

[原生图](../../assets/gray-color.json)通过 ImageRGBToYUV 拆出亮度与色度，用 ImageBlend 混合两张图的 Y，按彩稿 U、V 经 ImageYUVToRGB 还原，最后与所选灰阶混合。当前实例使用 YCbCr 转换。高亮、深色的 RGB 通道可能达到边界，保存时也有量化误差。

| set 参数 | 默认值 | 调整依据 |
|---|---:|---|
| `5.blend_factor` | 1.0 | 原稿 Y 的权重。0 用彩稿明暗，1 用原稿明暗。若要保留部分新光影，逐步减小，检查是否出现双轮廓 |
| `7.blend_factor` | 1.0 | 转回 RGB 后的彩色混合比例。0 为所选灰阶，1 为完整颜色。发丝或皮肤泛色时可降低 |

`draft tone.json gray-color --inventory layers.json` 后填步骤输入。参数均在 0–1 之间。默认值便于看原稿亮度与完整配色组合后的问题。颜色越过绳结、手指等边界时，换供色图或局部修色。此图无法自动配准、分割、识别材质或推断原作配色。
