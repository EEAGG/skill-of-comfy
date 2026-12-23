# character-sheet · 角色四视图与表情

用 `draft sheet.json character-sheet` 建计划。适合已有一套同画风的单人设定，要求输出两排、整版和可单独引用的八张图。只有一张原画时先补角度和细节，或按[角色指南](../character.md)精简连接。

| in | 填写方法 |
|---|---|
| image1–8、prompt1–8 | 依次给全身、脸、背面和五个服饰或造型细节。每条说明写对应的 `<Picture N>`，第一条定义 `<Subject 1>`。模板已添加 `subject_definitions:`。 |
| prompt9 | 统一身份、配色、线条、阴影和背景。可用 `--look cel` 只追加到这里。 |
| prompt10 | 四等分，依次正面、左转四分之三、严格左侧、背面。人物从头顶到鞋底完整可见。 |
| prompt11 | 四格正面肩像。把自动传入的 `<Picture 9>` 指定为造型参考，另写肖像景别。 |
| prompt12–15 | 从左到右四个表情，每格明确眼睛、眉毛和嘴型。建议平静、大笑、惊讶、佯怒。 |

| 输出 | 内容 |
|---|---|
| out1、out2、out3 | 四视图 3072×1536、表情 3072×768、整版 3072×2304 |
| out4–7 | 从左到右四张全身，单张 768×1536 |
| out8–11 | 从左到右四张表情，单张 768×768 |

两次使用 MiniMaxH3ReferenceToVideo，长度 5，各取第 0 帧。共用 AWQ、Ref2VA INT8、视频 VAE、BasicGuider、同一噪声。无 Turbo。可用 set 固定 `4.noise_seed`。默认 `5.sampler_name` 为 er_sde，`7.scheduler` 为 beta，`7.steps` 为 10，`7.denoise` 为 1。两排的 `70.ref_image_size` 和 `80.ref_image_size` 均为 max。调整分辨率需要导出后同步改裁切区域。

原工作流实跑生成过两排及八张切片。此模板固定正面表情与整版输出，用八个 ImageCropV2 提供独立端口，已通过节点和原生校验。检查切片边界后再用于视频。

[API 图](../../assets/character-sheet.json) · [短片卡片](cw-character.md) · [角色指南](../character.md)
