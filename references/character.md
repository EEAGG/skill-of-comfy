# 从角色设定到分窗短片

本页说明原生路线。若明确采用 Mie-Tela 的实验方案，给 `cw-character` 加 `--backend mie-tela --segments`，按[分段续接](mie-segments.md)复核角色构图和道具状态。

若从截图、半身图或片段起步，先看[人物资产试制](character-assets.md)，按需要补转面、服装、配饰、行为与声音。

先分清三类输入。**参考图**描述谁在场、画成什么样。**关键帧**给出某一帧的完整构图和姿态。**分段提示**交代相邻姿态之间如何运动。H3 的 Context Windows 节点只接模型和窗口参数。图片分别接在 Ref2VA 和 AddGuide 上。

| 手头素材 | 从哪里开始 |
|---|---|
| 原画和细节图，需要定稿 | [character-sheet](cards/character-sheet.md) 先出四视图，再据此出表情 |
| 已验收的设定图，需要控制人物、画风和动作 | [cw-character](cards/cw-character.md) 共用九张参考，另给五张场景关键帧 |
| 只有五张剧情图，想写四段动作 | [cw-story](20s.md) |
| 需要照着动作片或骨架表演 | [drama 或 cw-drama](drama.md) |

## 1. 先统一素材

从同一版原画导出全身、脸、背面和辨识度最高的服饰细节。先看脸型、发际线、配件左右、轮廓粗细和阴影分层。有冲突的图先重画或剔除。局部特写可以来自同一幅原画，没画过的背面细节要明确是新设计。转面时给四个角色位置留足手肘、头饰与鞋底的空间。

在技能目录执行，示例中的计划文件建议放在项目目录。

```powershell
.\comfy.cmd params character-sheet
.\comfy.cmd draft sheet.json character-sheet
.\comfy.cmd params cw-character
.\comfy.cmd draft film.json cw-character
```

外部文件用 `stage` 暂存，将返回的相对路径填入 in。优先分两次制作，先看四视图和表情的单张裁切，再按定稿绘制场景关键帧。关键帧已备好且希望连跑时，用 `draft both.json character-sheet cw-character`，第二步自动引用第一步的六个输出。仍需填场景参考、五张关键帧和提示词。若改变表情顺序，按实际内容调整引用。

## 2. 每图只说明它负责的特征

短片按 [H3 全参考模式](h3.md) 编写。新草稿自动拼接六字段。把角色定义分配给 prompt1–9，h3.summary 写目标，h3.retention_analysis 写保留与变化范围，h3.overall_soundscape 和 h3.non_diegetic_music 写声音。设定图继续使用原图像配方。

图注通过 StringConcatenate 合成共享文本。可以独立编辑每句，模型仍会综合解释全部图文。每个插槽没有单独的权重或生效时段。示例为短片的部分字段。

```text
prompt1   <Subject 1> is one courier. <Picture 1> shows the same person from four angles. Keep one person in the shot.
prompt2   <Picture 2> defines the courier's facial proportions and range of expressions. Use a single face.
prompt3   <Picture 3> defines the fringe silhouette and shoulder seam in three-quarter view.
prompt8   <Picture 8> supplies the empty hillside street, light direction and color palette.
prompt10  One fixed chest-up shot. Flat cel colors, one hard shadow, even outlines. Leave space above the hat. Soft wind, no speech.
prompt11  The courier notices a bird on the box and narrows both eyes.
prompt12  The bird lifts off in a short arc. The courier follows it with her eyes as it lands on the hat.
prompt13  The bird settles. The courier looks up, pauses, then laughs.
```

全身设定转到肩像时，明确可见的领口和肩线，给头饰留边，写清楚每张图只取造型还是取构图。表情图只供脸型和表情范围参考，避免把四格排版带进视频。若要检验某一条说明的作用，固定种子、图像、窗口和其他文本，仅改该句，同时复查动作节奏。

模板中 `ref_images.ref_image_0` 对应 `<Picture 1>`。设定图第二排额外引用第一排为 `<Picture 9>`。短片的编号重新从 1 开始，第九张是外部参考。需要减图时，先 `export`，同步修改每路 Ref2VA 的输入、图注拼接及编号，保留连续的插槽。设定图下排的自动参考也要顺延。移除闲置的加载节点，按[自定义图流程](compose.md)预检。

## 3. 把五个画面放在动作转折处

三路 Ref2VA 共用参考图、画幅和长度，分别追加一段动作。ConditioningCombine 按时间顺序合并，随后串接五个 MiniMaxH3AddGuide。所有引导和采样共用第一路 latent。BasicGuider 与 BasicScheduler 都接窗口节点的模型输出。

默认窗口长 124 帧，重叠 39 帧，起点每次前移 85 帧。以下帧号从零开始，包含两端。

| 窗口 | 画面帧 | 动作与锚点 |
|---|---|---|
| 1 | 0–123 | 0 建立人物和道具位置，104 确认视线与起飞前姿态 |
| 2 | 85–208 | 104 承接，148 约束飞行弧线，189 确认落点 |
| 3 | 170–293 | 189 承接，293 定格反应 |

104 和 189 位于两段重叠区中心。中间的 148 专门控制运动路径。五幅图保持机位、人物占画比例、光源和背景透视连续，给运动物体和帽顶留出空间。景别突变易出现重影，确需切镜可拆镜生成。

窗口按潜空间中心位置选择条件。三句动作没有精确到秒的切换开关。仅在整窗铺满时，总帧数为 `124 + 85 × (窗口数 − 1)`。改时长用 `draft film12.json cw-character --seconds 12`。脚本按 24 fps 计算可见帧，向上补齐为 17k+5，按原片比例移动中间三张引导图，再同步裁剪音画。12 秒采样 294 帧，保留 288 帧，最后一张放在 287。改时长后按实际动作复核引导位置，窗口增多时可能重复使用同一段提示。若提示会被跳过，延长时长或改用更少条件的模板。

## 4. 验收过渡帧

填完计划用 `plan film.json --live` 只查节点和时间线。要求生成时用 `plan film.json --submit`。超时沿用原文件 `--resume`。

1. 并排对照定稿、关键帧与两帧之间的生成画面。看脸型、发型、帽饰、服装标记、线条和阴影。背面、袖口、雀斑等细节单独检查。固定区域的颜色统计只能辅助判断配色。
2. 默认重点看 85–123、170–208 两段重叠区。逐帧看眨眼、视线、物体交接和运动边缘。实跑时整体造型稳定，但约第 164 帧有翅尖出画，第 198–201 帧有双眼闭合不同步，单看五个锚点会漏掉这些问题。
3. 用 `probe` 核对帧数、帧率、分辨率和音轨，再检查实际声音。保留原片，修复版另存并记录替换帧和音轨处理。只验证解码时说明未试听。

实跑依据是双排角色设定和一条 12.25 秒的单人中近景动画。参考图与同源关键帧共同参与，尚未单独对照各自贡献。大幅转身、全身长动作和多人同框需另测。库内适配版增加了独立裁切端口与音画裁剪，已做在线节点检查和原生 validate_prompt，未重渲染。
