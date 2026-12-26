# 按目标选工作流

H3 插件路径用 `mie 模板名` 查对应关系，参阅 [Mie-Tela](mie-tela.md)。

分镜交接用 [board](board.md)。从[剧本](story.md)到[逐镜意图](shots.md)，按需要画[站位](staging.md)、查[版本](continuity.md)、看[示例](board-examples.md)或核对[实拍剪辑](measured-edit.md)。

多份原始素材先用 [清单与候选比较](planning.md) 再选下表的工作流。

多步骤剪辑、成片验收、修订和复用见[制作与交付](production.md)。对齐图片的局部合成见 [patch](cards/patch.md)。

制作 MiniMax H3 视频时先看 [H3 提示词](h3.md)，成片检查见[验收与修订](review.md)。其他模型沿用对应模板。

[剧情与对白](drama.md) · [动作与骨架](motion.md) · [美术与场景](styles.md) · [连续长镜头](20s.md) · [组合](compose.md) · [模型选择](models.md) · [参数](parameters.md) · [诊断](instance.md)

本库有 50 个常用模板和 4 个旧任务兼容模板。用 `find 关键词` 缩小范围，再用 `params 模板名` 查看当前参数卡。表中推荐起点按已有素材和目标调整。

需要五张引导图、四段提示和 20 秒连续画面时，可用 `draft film.json 20s`。动作素材复用用 `draft move.json motion-reuse`。多图布景接动作选 `style-motion`，双图合成接保留原声的对白选 `cast-talk`。

| 目标 | 工作流卡片 | 选择和控制 |
|---|---|---|
| 人物操作道具、触发后保持 | [duo](cards/duo.md) → [edit-awq](cards/edit-awq.md) → [guide](cards/guide.md) 或 [guide2](cards/guide2.md) | [资产与镜头制作](assets.md) 中的 asset-action、asset-action-late。局部改稿保持背景可用 [patch](cards/patch.md)。 |
| 角色设定与画风延续 | [character-sheet](cards/character-sheet.md) · [cw-character](cards/cw-character.md) | [逐图说明、五张关键帧和分窗验收](character.md)。已有设定图可直接做视频。 |
| 剧情重演、道具插镜与对白 | [cw-drama](cards/cw-drama.md) | 原片用 drama，已有骨架用 cw-drama。按 [场景指南](drama.md) 选引导帧、人物动作与音轨。 |
| 长视频跟随动作 | [cw-pose](cards/cw-pose.md) | 动作原片用 motion-long，已有骨架用 cw-pose。[全段控制和窗口细化](pose-long.md) |
| 连续长镜头 | [cw-story](cards/cw-story.md) · [cw-keys](cards/cw-keys.md) · [cw-fl](cards/cw-fl.md) · [cw-i2v](cards/cw-i2v.md) · [cw-t2v](cards/cw-t2v.md) | 五图分四段提示用 cw-story，共用一条提示用 cw-keys。首尾图、单图、纯文字各用 cw-fl、cw-i2v、cw-t2v。时长走 --seconds。 |
| 原创角色与场景底图 | [image](cards/image.md) · [image-sakura](cards/image-sakura.md) · [image-awq](cards/image-awq.md) | image 带微细节。平涂优先 image-sakura，指定 AWQ 用 image-awq。先写主体、位置和光源，再定材质。 |
| [人物资产库](character-assets.md) | [duo](cards/duo.md) · [character-sheet](cards/character-sheet.md) · [patch](cards/patch.md) | 从片段建立人物主档，按镜头需要补足服饰、表情、动作和样音，回拍核对。 |
| [灰度稿上色](grayscale.md) | [edit-awq](cards/edit-awq.md) · [gray-color](cards/gray-color.md) | 原稿已有灰阶光影时，先试色并核对配准，再用原稿明暗和候选颜色合成。 |
| [线稿上色](coloring.md) | [edit-awq](cards/edit-awq.md) 或 [duo](cards/duo.md) · [reink](cards/reink.md) · [patch](cards/patch.md) | 单图文字定色、双图参考配色。已有同位置色层时可合成原线，局部问题只回贴局部。 |
| 单图局部改稿 | [edit](cards/edit.md) · [edit-sakura](cards/edit-sakura.md) · [edit-awq](cards/edit-awq.md) | image1 提供构图。先列保持不变的脸、机位及轮廓，再写一项改动。保持平面色块可选无微细节版本。 |
| 两图分工合成 | [duo](cards/duo.md) | 用 <Picture 1> 指定身份、体型和服装，用 <Picture 2> 指定姿势或背景。写清左右及遮挡顺序。 |
| 同一场景的关键姿态序列 | [keys5](cards/keys5.md) · [extend2](cards/extend2.md) | 从文字创建五图用 keys5，已有 image1 续两图用 extend2。各 prompt 按时间顺序描述定格，锁定服饰、画幅和地平线。 |
| 写实空间与灯光设计 | [krea](cards/krea.md) | 先指定景别、消失点与主光方向，再写人物或产品材质。原型竖构图，转横向须同时调整两处画布。 |
| 参考画风和布景迁移 | [krea-ref](cards/krea-ref.md) · [krea-pair](cards/krea-pair.md) · [krea-trio](cards/krea-trio.md) | 按素材数选一到三图。建议依次交代主体、环境、材质风格。多图条件共同生效，提示须明确各图职责。 |
| 纯文字短镜头 | [t2v](cards/t2v.md) · [t2v-awq](cards/t2v-awq.md) · [t2v-20](cards/t2v-20.md) | 可保持长镜，也可按信息变化切镜。默认 Sakura，指定 AWQ 选 t2v-awq，需无加速路线选 t2v-20。 |
| 锁定首帧后运动 | [i2v](cards/i2v.md) · [i2v-portrait](cards/i2v-portrait.md) | image1 是起点。写主体运动方向、速度和运镜。竖画幅用 i2v-portrait。 |
| 收束到指定尾图 | [l2v](cards/l2v.md) | 从末帧反推起势。 |
| 多图自由参考 | [ref2](cards/ref2.md) · [ref3](cards/ref3.md) | 图片按取材职责接入。镜头数由叙事决定。 |
| 角色自由换镜 | [identity](cards/identity.md) | image1 提供身份和造型，镜头可以重新构图。明确保留特征和新景别。要从指定画面起步用 i2v。 |
| 两端定姿转场 | [fl2v](cards/fl2v.md) · [fl2v-portrait](cards/fl2v-portrait.md) | image1 起点，image2 终点。保证左右一致，说明过渡路径。竖屏用 fl2v-portrait。 |
| 中间姿态约束 | [guide](cards/guide.md) · [guide2](cards/guide2.md) | image1、2 是首尾。image3 和可选 image4 依时间给转折姿势。多一个转折用 guide2。 |
| 动作卡点 | [guide-audio](cards/guide-audio.md) | image1、2 为首尾，image3 为中间姿势。让 210.frame_idx 对准 audio1 的重拍，默认 36 帧。 |
| 手与道具接触 | [contact](cards/contact.md) | 固定机位和接触物。首尾之外四图分配给接近、接触、受力、放开。音效时间随锚点同步设计。 |
| 单独提取可复用骨架 | [pose-map](cards/pose-map.md) | 仅提取 video1 的人体骨架。相同动作跨造型使用时保存一次，后续不再检测。 |
| 单图动作迁移 | [pose](cards/pose.md) | image1 给首图，video1 给轨迹。轻约束用 gentle，单人用 solo，舞步用 footwork。 |
| 双人动作与身份控制 | [pose-cast](cards/pose-cast.md) | 有动作原片和两张肖像时选用。image1 的站位与视频对齐，按画面左右分配肖像，固定机位。 |
| 骨架驱动换景重演 | [pose-replay](cards/pose-replay.md) · [pose-hd](cards/pose-hd.md) | 只有骨架用 pose-replay。还要原视频引导声音用 pose-hd，video1 取声、video2 给骨架。 |
| 按声音引导短镜头 | [audio-i2v](cards/audio-i2v.md) · [audio-fl](cards/audio-fl.md) | audio1 引导音画，允许生成新声音。image1 是首帧，指定尾图 image2 时用 audio-fl。 |
| 保留指定对白原声 | [dialogue](cards/dialogue.md) | image1 定首帧。audio1 既引导生成也直接作为输出音轨。单说话人、短句、脸部无遮挡，另验嘴型。 |
| 镜头剪辑与完整母带 | [cut-master](cards/cut-master.md) | 按四个镜头的五段取帧表组合，末镜头取两段。audio1 使用完整配乐或对白。 |
| 插镜与延迟音效 | [cut-foley](cards/cut-foley.md) | 按 A→B→C→A 取画面。A 保留分段原声，B 抽取音效，以静音段控制延迟。 |

旧任务按原名调用。新增长镜头默认使用原生窗口。选用 Mie-Tela 的多提示词或姿态长片见[分段续接](mie-segments.md)。[segment](cards/segment.md) · [ending](cards/ending.md) · [t2v-30s](cards/t2v-30s.md) · [join4](cards/join4.md)
