# cw-character · 多参考角色短片

用 `draft film.json cw-character` 建计划。默认 1024×576、24 fps、294 帧、12.25 秒。`out1` 为带生成音轨的 H.264 MP4。

| in | 填写方法 |
|---|---|
| image1–6 | 四视图整排、表情整排、四分之三侧面、大笑、惊讶、佯怒。与设定模板的 out1、2、5、9、10、11 对应。 |
| image7–9 | 配角或动物、空场景、道具。允许换用途，同步改说明。 |
| prompt1–9 | 逐图说明，对应 `<Picture 1>` 到 `<Picture 9>`。新计划自动加 `subject_definitions:`。其余共用字段见 [H3 规范](../h3.md)。 |
| image10–14 | 同画风的五幅完整场景，依次对应第 0、104、148、189、293 帧。不加入 Picture 编号。 |
| prompt10 | 共用机位、人物比例、配色、线条、光源、环境声和对白要求。`--look` 只追加到这里。 |
| prompt11–13 | 依次描述起势、运动和收束。后一段从上一段的落点继续。 |

**常调项**　用 `--size 1024x576 --seconds 12.25` 同步三路画布、采样长度、关键帧和音画裁剪。set 的 `11.noise_seed` 固定对比种子，`50.frame_idx`、`51.frame_idx`、`52.frame_idx` 调中间三帧，`53.frame_idx` 保持末帧。默认 -1 指采样末帧，有补帧时用可见末帧的绝对编号。输出 `18.format.codec.encoding.crf` 默认 14。

**采样**　AWQ、Ref2VA INT8、视频及音频 VAE，参考尺寸 match。REF2V Turbo 的 `5.strength_model` 为 1，配合 `8.steps` 4、`8.scheduler` simple、`8.denoise` 1 和 `10.sampler_name` res_multistep。节点 21 的 context_length 124、context_overlap 39、fuse_method pyramid、sequential_steps 0、carry_frames 5，启用 freenoise 和 split_conds_to_windows。详见 `show cw-character`。

原工作流实跑过单人中近景。此模板统一了编号并增加音画裁剪，已通过节点和原生校验。新时长的分窗可用 `plan film.json --live` 查看，注意核对 regions。

[API 图](../../assets/cw-character.json) · [设定图卡片](character-sheet.md) · [角色指南](../character.md)
