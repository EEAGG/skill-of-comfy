# 美术、场景与配音

已有线稿时先看[上色与保线](coloring.md)。区分必须保留的造型线和可由色块表达的明暗、远景纹理。

`looks` 返回六套可直接复用的美术短语和建议底图。用 `draft 任务.json 模板 --look 名称` 将相同短语追加到每一步非空提示的末尾。也可仅给某一步填 look。它只改提示词，模型、LoRA 和采样器按所选模板保持不变。以下为可编辑的创作起点，未逐套做画质对比。

| 画面目标 | 底图与参数 | 接续与可调重点 |
|---|---|---|
| 赛璐璐角色 | `image-sakura --look cel`，6 步、CFG 1、无细节 LoRA | edit-sakura 改局部，identity 换机位。强调轮廓、色块和固定服饰。 |
| 水墨留白 | `image-sakura --look ink` | 用 i2v 做水波或薄雾，一次只让一个区域运动。现有水墨样张可用 krea-ref。 |
| 服装、织物与材质插画 | `image --look detail`，微细节 0.8 | edit 保留角色，keys5 出分镜。纹理过重时只把细节 LoRA 降至 0.7。 |
| 电影夜景 | `krea --look film`，8 步、CFG 1 | 在布景中指定暖灯和冷环境光的方向。krea-pair 接人物图和场景图，pose 接动作。 |
| 棚拍产品 | `krea --look studio` | 有商品参考改 krea-ref。i2v 控制缓慢推镜，fl2v 约束转台起止角度。 |
| 室内空间 | `krea --look interior` | krea-trio 提供人物、空间和材质三参考。先写窗位、门框和机位，再分配人物。 |

## 可组合配方

- `draft scene.json style-motion --look film --preset solo` 先用 Krea2 双参考生成 960×1216 的构图，再接 480×608 的 pose。p1.image1 给身份、p1.image2 给空间，提示中安排与动作源一致的站位。p2.video1 放 24 fps 轨迹，默认 107 帧。多角色移除 solo。
- `draft talk.json cast-talk` 先用 H3 Image AWQ 双图合成 1792×1024，再接 896×512 的 dialogue。p1 提示可写 “Use the subject and clothes of <Picture 1>, seated in the room of <Picture 2>, medium close-up, lips clearly visible.” p2 写说话人、台词和表情，audio1 放对白。默认 124 帧，录音约 5.167 秒，长度偏差不超过 0.06 秒。更改 7.length 同步裁好录音。保留输入音轨内容，封装可能重新编码。嘴型需另验。
- `draft story.json 20s` 完成五姿态四段长镜头。若要求维持水墨或平涂，优先选用五张现有风格图配 cw-story，按需降低节点 6 的微细节，节点 5 的加速强度不动。见 [窗口时间轴](20s.md)。
- 已有短片需要剪辑时用 [cut-master](cards/cut-master.md) 或 [cut-foley](cards/cut-foley.md)。统一帧率与画布，前者回贴整轨，后者混入延迟音效。不能把剪辑作为新增连续长镜头的默认路线。

Krea2 一至三张参考按输入数选 krea-ref、krea-pair、krea-trio，style_reference 起点 0.88。画风遮盖构图时先减 0.05。H3 的 duo 则用于显式分配两张图各自提供的身份、姿态或场景。两套模型使用各自编码器和 VAE，跨模型交接用图片文件。
