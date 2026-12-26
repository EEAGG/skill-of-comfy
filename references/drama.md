# 有动作参考的剧情片

本页说明原生路线。若明确采用 Mie-Tela 的实验方案，给 `cw-drama` 加 `--backend mie-tela --segments`，按[分段续接](mie-segments.md)复核引导点之间的动作与原音同步。

[参数与完整模型](cards/cw-drama.md) · [骨架设置](motion.md) · [长动作原理](pose-long.md) · [组合规则](compose.md)

## 选路线

| 手头有什么 | 选什么 | 先做的判断 |
|---|---|---|
| 有原速排练或旧片，剧情依赖动作、道具、切镜、台词 | `drama` | 从原片提取一次骨架，再用 cw-drama 生成。准备新造型时换掉原片引导图。 |
| 已经有按整段时间线绘制的骨架视频 | `cw-drama` | 直接复用 pose-map.out1 或 pose / pose-cast 的 out2。 |
| 长动作主要看走位，只有首图和肖像 | `motion-long` 或 `cw-pose` | 不需要额外画面锚点，接受新声音。 |
| 无动作片，只有文字、首尾图或分镜 | [分析素材与比较候选](planning.md) | 先区分时间锚点与参考素材，再比较工作流。不要用空视频伪造骨架。 |
| 不超过 107 帧的短动作、单句对白、精确剪辑 | pose / guide / dialogue / cut-master | 短片选对应模板。要求逐帧硬切或物件像素不变时预留后期插镜。 |

## 从剧情事件挑关键帧

先写一张表，每行一个动作或镜头。记录起止帧、谁做什么、前后状态、哪一帧必须看见什么、谁在发声、画面该保持还是切换。把表中**不能仅从人体姿态推断**的内容优先放入 guides。所有帧号从选定片段的 0 开始，24 fps 下按秒数乘 24 四舍五入。第 0 帧只放 image1。引导帧必须在交付时长内，不能用模型补齐的尾帧。

| 场景 | 如何选图 | 运动、物件及对白 |
|---|---|---|
| 同机位走路、转身、舞蹈 | 首图对齐头脚和朝向。转身将要遮脸、越过前景或转完露面时，选能辨认角色的清晰帧。动作中途用过渡姿态。 | 完整轨迹交给骨架。不要在每个节拍都放停稳图。脚完整入镜可开 footwork。 |
| 双人互动、交叉走位 | 入画时定服装、远近和左右。遮挡前后各选一张可认人的图。 | 肖像编号跟人走。提示写“甲从左绕过乙，之后在右”。检测上限 2 不等于跟踪身份。不要让两人共用肖像。 |
| 对话正反打、听者反应 | 选反打后第一张稳定近景，保持视线轴、眼镜和衣领。需要沉默时给一张自然闭口反应。 | 提示写清发声人和画内人。画外台词对应听者的闭口、呼吸和视线，不给听者安排说话动作。避免用一串张嘴图锁死口型。 |
| 递物、握把、落钥匙 | 取接近、接触、受力或转交、释放中最关键的状态。清楚显示手指、物件朝向、支撑面。 | 先写物件归属和最终位置。例：“右手松开钥匙后退出上缘，钥匙齿朝左下，仍在桌面”。核对交接后是否复制一件。 |
| 静物特写、无人空镜、道具停留 | 在进入后、停留中部、离开前各挑稳定构图。长停留或出现多余动作时再补中间帧。 | 用同方向、同大小、同光线的物件图。手不应回来时，中间图只留道具。无人体时提高 ControlNet 强度不能锁定物件。画外声可跨镜连续。 |
| 室内切室外、背影离场 | 选切出前最后稳定表情和切入后第一张能看清环境、衣服背面、包和步向的图。 | 写清硬切、机位和去向。背影时少用正脸约束。让室内对白收尾后接室外声。 |
| 连续镜头、缓慢推拉 | 选同空间、同光位、透视渐变的图。避免突然插入另一个机位。 | 参考片本身要连续。窗口边界是计算位置，不能当作分镜点。 |

同一帧有多个目标时合并到一张图。优先选择清晰、无遮挡、没有字幕和运动模糊的图。原片重演可抽原图。换场景、换演员时只复用时间和骨架，改用新设计的首图、肖像和同姿势引导图。原图会把旧人物或背景带回来。

## 动作与身份

- video1 在提取步骤是原片，在生成步骤是骨架。统一 24 fps、同一时间起点和相近宽高比。先检查画面有无镜像、主体是否出框、裁切是否切手脚。末帧补齐由脚本处理。
- image1 给构图和开场姿态。image2、image3 分别对应第二、第三张参考图。按角色分配，正反打时不按画面左右重新编号。单人可删 image3，只用首图时连 image2 一并删掉，提示也删掉不存在的图片编号。
- 单人用 `--preset solo`。近景交互默认保留手和脸。远景关节点漂移先调整检测或换参考，远景只需躯干时选 body。需要脚步选 footwork。上述选项在提取时用，复用骨架无需再提取。
- 人体位置偏离先检查参考，再把 30.strength 从 0.85 每次减或加 0.05。僵硬往下调，动作太松往上调。缺道具、错景别先改引导图和提示。局部形变先看骨架和引导图是否冲突。

## 对白与声音

| sound | 输入与成片 | 用法 |
|---|---|---|
| original（默认） | audio1 送入首帧声音引导，裁到目标时长后直接作为输出音轨 | 已定稿台词、必须保留说话人或精确节拍。AAC 可能重编码。 |
| guide | audio1 只引导生成，使用模型新音轨 | 排练节奏、临时配音、拟音节拍。声音和台词可能改变。 |
| generate | 从 in 删除 audio1，模型自行生成声音 | 无录音、允许自由环境声。不要承诺准确复述台词。 |

original 和 guide 都使用与画面从零对齐的**整条音频**，含片头静默、对白间隙、画外音和结尾留白。音频与目标时长相差不得超过一帧，优先精确匹配。先把分句排到同一时间轴，录音晚进就保留前面的静默。original 需要环境声和音乐时先混成完整母带。镜头切换不等于声音切换。提示按时间顺序写“谁在镜内、谁说话、台词、人物反应、下一次切镜”。note 只供人读，必须把重要要求也写进 prompt1。

## 使用

命令接在 comfy.cmd 后。仅需一种入口。原片和音轨应先选取同一段素材，按要求执行时直接提交一次。

```text
draft take.json drama --source "排练片.mp4" --guides "48,71,96,140,185" --sound original --size 384x672
draft reuse.json cw-drama --guides "48,71,96,140,185" --sound guide
```

第一条会暂存原片和自动抽取的首图与选中帧，不启动采样，不抽取原声。第二条直接填已保存的骨架和引导图。省略 --guides 时生成一条待填的空记录，按需求增减。外部图片、骨架和音轨用 stage 转为共享输入名。也可在同一计划中引用前面生图步骤的 `@still.out1`。填好后 `plan take.json --submit`，中断后原计划 `--resume`。仅设计时 `plan take.json` 会列出引导帧、声音模式和时间轴。

以下为生成步骤示例，前一步 id 为 p1，素材长 240 帧。图和音频名需换成项目实际输入。

```json
{
  "id": "film",
  "use": "cw-drama",
  "in": {
    "video1": "@p1.out1",
    "image1": "opening.png",
    "image2": "speaker.png",
    "image3": "listener.png",
    "audio1": "mix-10s.wav",
    "prompt1": "Warm live-action café lighting. [Shot 1] A static two-shot frames <Subject 1> on the left sliding the envelope toward <Subject 2> and releasing it. In a soft low voice (S1) says <d>[Chinese] 给你</d>. [Shot 2] At 00:04.000, the camera cuts to the still envelope as the empty hand withdraws. The sender (S1) says in an off-screen voiceover <d>[Chinese] 到家再拆</d>. [Shot 3] At 00:07.700, the camera cuts to the listener nodding with lips closed."
  },
  "h3": {
    "subject_definitions": "<Subject 1> is the sender from <Picture 2>.\n<Subject 2> is the listener from <Picture 3>.\n<Picture 1> establishes the café and seating in [Shot 1].",
    "summary": "A sender leaves a letter for a friend in a café.",
    "retention_analysis": "Preserve the café layout and both identities. Keep the same sealed envelope through the cut.",
    "overall_soundscape": "Low café chatter and paper sliding over wood.",
    "non_diegetic_music": "N/A",
    "cues": [{"frame":71,"slot":"prompt1","object":"信封","before":"甲手中","after":"桌面"}],
    "checks": ["信封只交接一次","切镜后信封静止"],
    "review": "sample"
  },
  "guides": [
    {"frame":48,"image":"touch.png","note":"甲触碰信封"},
    {"frame":71,"image":"release.png","note":"手离开"},
    {"frame":96,"image":"insert.png","note":"静物开始"},
    {"frame":140,"image":"hold.png","note":"中段保持"},
    {"frame":185,"image":"reaction.png","note":"乙听画外音"}
  ],
  "sound":"original",
  "set":{"7.width":384,"7.height":672,"30.strength":0.85}
}
```

## 《夺还》C 版实测与验收

原速 449 帧、18.71 秒、384×672。取原片局部第 0 帧为首图。以下帧号是这个片段的事件位置，不要等比例套用到其他故事。

| 追加帧 | 用途 |
|---|---|
| 102、130 | 钥匙落桌，手指松开 |
| 152 | 切入女主近景 |
| 244、253、263、275 | 钥匙插镜开始、手离画、静止、插镜结束 |
| 284、398 | 回人物反应、室外走远 |

仅用骨架时复现 3 个切点，遗漏第二次钥匙插镜。加七图后 5 个切点齐全，手却重新碰钥匙。C 版同时补 253、263 两图、细化手离画提示、引入声音条件并保留原声。五处切点误差最大 3 帧。第 360–368 帧附近仍有嘴唇多动。此结果没有单独分离每项改动的贡献。

验收时按事件表逐项看切镜前后、手与道具接触和释放、空镜中段、人物转身、身份与视线、画外音期间和句尾嘴型。原声音轨对齐不保证口型一致。缺失插镜先补稳定构图，凭空伸手先补无手中间图，人物重复先检查两段采样的接线。局部问题保留已有骨架，只重做生成步骤。换演员、可变引导数和其他音轨模式没有与 C 版相同的画质验证。
