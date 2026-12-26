# 肢体、身份与交互控制

[Mie-Tela](mie-tela.md) 的短段姿态控制使用 INT8。长窗双阶段优先原生，也可试用[分段骨架控制](mie-segments.md)。

跨镜头动作、物件状态和对白要一起控制时，选 [drama 或 cw-drama](drama.md)。

## 动作来源决定方法

| 已有素材 | 推荐配方 | 控制对象和交接 |
|---|---|---|
| 需要跟随长视频动作 | [motion-long 或 cw-pose](pose-long.md) | 自动采用整段骨架控制与窗口细化。 |
| 一张人物图，想换机位 | [identity](cards/identity.md) | REF2VA 参考外观，允许构图改变。固定开头用 i2v。 |
| 首尾姿势，中间须转身 | [guide](cards/guide.md) 或 [guide2](cards/guide2.md) | 首尾放 image1、2，中间姿态从 image3 起。需要节拍用 guide-audio。 |
| 要拿杯子、拉椅子或递物 | [contact](cards/contact.md) | 首尾之外，给手和道具的四张中间关系图。骨架只能描述人体关键点。 |
| 动作原片加一张构图图 | [pose](cards/pose.md) | R1 路线，4 步，控制 0.83。R2 的 0.72 通过 gentle 选取。 |
| 动作原片加首图、两张肖像 | [pose-cast](cards/pose-cast.md) | R3 路线，20 步无 Turbo，控制 0.70。减少相互遮挡。 |
| 一套表演重复换人、换衣或换景 | [pose-map](cards/pose-map.md) 一次 → [pose-replay](cards/pose-replay.md) 多次 | 先存无声骨架。重演沿用 HD2 的 20 步和 0.70，去掉独立原声条件，输出新声音。 |
| 预制骨架还要动作源的声音引导 | [pose-hd](cards/pose-hd.md) | video1 只取声，video2 只取骨架。HD1 用 4 步、0.85。HD2 用 preset=base20。 |

## 从动作片到多套造型

用 `draft take.json motion-reuse --preset footwork`。填 p1.video1 为 stage 后的原片名。p2.video1 已连接 `@p1.out1`，p2 的 image1 是同机位首图，image2 和 image3 顺序对应画面左、右两人。prompt1 写服饰、位置、运动方向、环境及声音。复制 p2 时改为唯一 id，继续引用 p1。已有骨架直接从 pose-replay 开始。

例如同一段双人侧步，第一版保留录音引导，第二版重做场景和声音。以下相对文件名需换成项目输入。

```json
{
  "seed": 2731,
  "steps": [
    {"id":"take","use":"pose-cast","preset":"footwork","in":{"video1":"dance.mp4","image1":"stage.png","image2":"left.png","image3":"right.png","prompt1":"Locked full shot. Left dancer in blue, right dancer in gold. Both step left, pause, then pivot together."},"set":{"23.max_detections":2,"30.strength":0.7}},
    {"id":"newset","use":"pose-replay","in":{"video1":"@take.out2","image1":"courtyard.png","image2":"left.png","image3":"right.png","prompt1":"Same synchronized side step in a sunlit courtyard. Fixed full-body shot, quiet footsteps."}}
  ]
}
```

pose 和 pose-cast 的 out1 是正片、out2 是无声骨架。pose-map 的 out1 才是骨架。外部 MP4 只能核对格式，需自行确认给的是骨架。检测与关键点都只需做一次。motion_audio 仅用于 pose 与 pose-cast，省略时有音轨就引导，无音轨就移除引导。显式 false 忽略声音，true 要求有声。引导并不保证原样保留录音。

## 采样和微调

1. 参考 24 fps、107 帧。迁移时 7.length 与动作、骨架和取声视频帧数一致，使用 17k+5，如 73、90、107、124、158。先将非标准源裁到相容长度，保持声画同步。仅提取时支持其他帧数的 24 fps 原片。图 37 与 7 的宽高同步改，居中裁切时头脚须留边。
2. RT-DETR 找人，SDPose WholeBody 提关键点再绘制，Fun ControlNet Union 施加动作。单人用 solo，脚步用 footwork，远景仅身体和头部用 body。预设只选一个，叠加用 set，例如 `{"23.max_detections":1,"26.draw_feet":true}`。遮挡、多人交叉或双手重叠时优先改动作源构图，关键点无法保证身份绑定。
3. 漏人先将 23.threshold 从 0.40 降到 0.35。关节漂点把 26.score_threshold 从 0.30 加到 0.35。手部太小先关 26.draw_hands。动作不跟随先核对方向和首图，再将 30.strength 加 0.05。肢体发僵则减 0.05，或略提前结束 30.end_percent。一次改一项。
4. REF2VA INT8 + AWQ，simple、res_multistep、denoise 1。4 步版专用 REF2V Turbo 1.0。pose-hd 的 base20 同时移除该 LoRA、重接模型并设置 20 步。不能只把 4 改成 20。长动作视频用 [motion-long 或 cw-pose](pose-long.md)，在同一时间轴先控制、再按窗口细化。不要直接串联两种补丁。

## 接触动作的四个锚点

contact 使用 FL2VA 8 步、158 帧，默认 image3–6 放在 34、66、92、136 帧。拿杯示例依次是手靠近把手、指节合拢、杯底离桌、落杯松手。桌沿、手的左右和杯柄方位始终一致。按目标秒数乘 24 取整改 19、21、23、25 的 frame_idx，保持严格递增且不碰首尾。audio1 放同节奏的拟音。要交付原声用剪辑母带。

本轮 pose-map 实跑 480×608、107 帧、24 fps，全片逐帧检测到可见像素，未对每个关节的跟踪精度评分。姿态迁移画质沿用历史证据，逐图依据见卡片。
