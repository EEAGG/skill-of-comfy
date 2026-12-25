# 线稿上色与局部保线

先看大块灰色是否承载固有色、投影、衣褶或背景渐变。有这些信息时转到[灰度稿上色](grayscale.md)。线边的抗锯齿和扫描纸灰要另作判断。

先确定画面里哪些信息可以重画。把原线、色彩依据、允许变化的明暗和必须保持的笔画分别记入[素材清单](planning.md)。比如眼神、唇形和角色标志可能需要严格保留，远处水波则可交给色块。画师要求每笔都留时，单独保存原稿，检查完整轮廓与颜色边界。需要可编辑分层时另交源稿与候选色层，明确合成 PNG 的局限。

## 按素材选起点

| 创作需求 | 从哪里开始 | 何时继续处理 |
|---|---|---|
| A 只有线稿，或正在试色 | [edit-awq](cards/edit-awq.md) 输入线稿，按物件写颜色、光源和允许的阴影 | 颜色正确且线形可接受即可交付。跨镜配色漂移时找已批准的色稿 |
| B 有色稿或角色设定 | [duo](cards/duo.md) 图 1 定构图、线形和裁切，图 2 只定色调和材质 | 查图 2 的视角、物体、服装有没有混入。污染明显时裁取色样或退回文字定色 |
| C 已有合适彩稿，要保留原线 | [reink](cards/reink.md) 图 1 为原线，图 2 为对齐的 A、B 或其他色层 | 全图保线会改变高光、阴影与远景。按受影响范围选[局部贴回](cards/patch.md)或全图合成 |

C 可以接在 A 或 B 之后，不再采样。先在原尺寸切换叠看，核对发尖、衣缝和五官。相同长宽只说明画布一致。线条跨过色块边界时先换稿、校正对应位置或重生成。减小透明度通常只能把重影变淡。

**输入检查**　留存原稿。扫描件先检查歪斜、纸色、透背和浅铅笔，必要时在副本上校正。透明黑线先以白色衬底导出不透明副本。黑底反白、彩色线条、网点、排线密集的原稿要另试，正片叠底会影响色相或明度。线稿与彩稿的方向、尺寸和裁切须一致。避免为迁就默认尺寸直接拉伸。

## 在本机执行

命令接在 `comfy.cmd` 后。以下分行示范 B 与可选的 C，文件名、选区和提示词按当前素材换。只有一张线稿时，第一组清单和 stage 只列原稿，改用 edit-awq。

```text
inventory colors.json ink.png palette.png --goal image
routes colors.json
draft paint.json duo --inventory colors.json
stage ink.png palette.png
plan paint.json --preview --native-only
plan paint.json --submit --native-only
```

建清单后填 observation 和 role，两张图均为 reference。比较候选后在 choice 说明各图用途，再 draft。把 stage 返回值按顺序填入步骤 in，补 prompt1、按原构图核对 `5.width` 和 `5.height`。同样的输入数量也可能匹配合成模板，语义参考用 duo。核对参考 VAE 接线和预检后再按授权提交。以下提示示范分工，单图时删除图 2 句，逐项换掉颜色和造型。

> Color the line drawing in <Picture 1>. Keep its crop, silhouette, expression, hair tips, star shape and garment seams. Use <Picture 2> for the palette only. Show only the close-up from <Picture 1>. Soft black hair, a pale blue silver star, deep brick red scarf, muted ochre raincoat, deep teal cabin. Flat local colors with one restrained cel shadow. Keep the thin ink outlines.

确认彩稿后，用实际选中稿替换 paint.png，重新登记两张输入，按前述流程填清单、暂存路径与参数。C 无需提示词。

```text
inventory layers.json ink.png paint.png --goal image
routes layers.json
draft restore.json reink --inventory layers.json
stage ink.png paint.png
plan restore.json --preview --native-only
plan restore.json --submit --native-only
```

## 从问题倒推调整

1. **检查底色**　先单看彩稿和原线。用 `5.blend_factor=0` 检查去线后的色层。已无描边的底色可把 `4.blend_factor` 设为 0。保留源文件，按种子记录分支。
2. **处理粗线或双线**　彩稿自身已有细黑边时，先比较直接叠线与闭运算后叠线。只改一个变量。核宽随实际线宽调整。太小会留两道线，太大会填掉细节，尤其是眼睛与下唇。几何错位先解决位置。
3. **选择合成方向**　少量线要修，就用彩稿作 patch 的 image1，保线版作 image2，只贴鼻嘴等必要区域。大部分线要留则交换输入，把眼睛等敏感细节还原。选区边缘落在平缓色面，羽化不能横切笔画。检查框外像素、框内高光和接缝。复杂轮廓另做精细蒙版。
4. **按用途验收**　原尺寸检查线条加粗、断线、色块越界和双轮廓。缩到交付尺寸看视线、层次与背景是否抢戏。连续镜头另查跨帧闪动。记录选定的彩稿、合成图、原稿版本、实际种子与未解决偏差。

## 局部量测

`inkcheck` 离线读取不透明图片，依赖 Pillow、NumPy、SciPy。先在原稿圈出有少量黑线、底色较浅的矩形。取色时在候选和色稿上分别标同材质、同光照位置。坐标为左上原点的 `[左,上,右,下)`，不含右、下边界。下面只演示格式。

```json
{
  "threshold": 100,
  "lines": {"mouth": [410,380,475,422], "nose": [385,296,450,367]},
  "colors": {"coat": {"sample": [721,457,789,490], "target": [721,457,789,490]}}
}
```

```text
inkcheck ink.png paint.png restored.png --regions regions.json --reference approved.png
```

只查线可省略 colors 和 --reference。threshold 为 1–254 的整数，按亮度划分暗像素。同批候选沿用相同框和阈值。`exact_f1` 为原线与结果暗像素交集的两倍除以两者数量之和。`dark_ratio` 为结果与原稿的暗像素数量比。`missed_gt2` 和 `added_gt2` 统计框内距对方最近暗像素超过 2 px 的漏线和新增暗点。阴影、黑发、底色、高光和框边会干扰判断。`rgb_mae` 比较两框 RGB 通道中位数的平均绝对差，`mean_rgb_mae` 等权平均各色框，不能代替感知色差。不要据此设统一通过线。

## 《雾灯》近景实测

同一张从彩色近景制备的白底细线稿，1152×640。H3-Image INT8 ConvRot、AWQ、参考 VAE、6 步、Euler/simple、CFG 1、denoise 1，无 LoRA。实际采样种子 24101、24102、24103。B 用含狼像的较远景作色彩参考，原彩色近景仅用于制稿与事后比色。三次均未看到狼像和桌面混入近景。

- 同一批八处色样，A 的平均通道差 22.19，B 为 13.92。海面和发夹改善明显，肤色仍偏亮。颜色分数不能证明轮廓保真。
- 鼻与嘴两框按三种子等权平均，B 直接叠线的暗像素比为 2.18，闭运算核 3 后为 1.35，核 5 后为 1.21。后者的 F1 为 0.905，原线已参与合成，不能解读成模型自身的还原率。
- 全图合成让海面出现硬黑波纹，瞳孔高光被切开。用 B 作底，仅贴回核 5 结果的鼻嘴区，三组框外都与 B 的 RGB 一致。该镜头选区左上 (379,289)，尺寸 104×143，向内羽化 8 px。保留更多原线时可反过来恢复眼眉区。
- 另试近乎无描线的色块提示后以 0.88 叠线，八处色差降至 12.18，前两组仍有明显重影。提示与混合强度同时变化，无法把差异单独归于其中一个参数。

这里验证的是一个近景的三次采样。换手绘扫描稿、透明稿、粗线或连帧素材时，重新选框并做小样。
