"""Intent routing and reusable art direction. All data lives beside the skill."""
# Each family has one default and variations for other input sets.
FAMILIES=[
("gray-color","灰度稿保明暗上色","灰度填色 灰白线稿 灰阶上色 灰度上色 明度 保灰 原画 素描 黑白上色 grayscale grisaille yuv","image1 是灰度原稿，image2 是已对齐的彩稿。先读 wiki grayscale 检查溢色和亮部。"),
("reink","线稿保线合成","线稿上色 线稿 上色 重新描线 原线 回贴 叠线 色层 平涂 lineart colorize reink","image1 是不透明白底线稿，image2 是同尺寸、同位置的色层。用 wiki coloring 判断是否需要回贴。"),
("patch","局部改稿贴回原图","贴回 蒙版 合成 修补 光晕 道具 表情 差分 保持背景","image1 为原图，image2 为对齐改稿。按 params patch 修改矩形和羽化，只合成选区。"),
("character-sheet","角色四视图和表情图","人设 角色设定 三视图 转面 表情包 角色一致性 多参考图 独立提示词 动画 画风 character sheet turnaround","八张同风格参考逐图说明，先生成四视图再引用它做表情。见 wiki character。"),
("cw-character","多参考角色短片","短视频 长视频 角色一致性 画风一致性 多参考图 独立提示词 四视图 表情图 关键帧 分窗 剧情 动画 context windows ref2va","九张共享参考、五张引导图和三段动作。默认 12.25 秒。见 wiki character。"),
("cw-drama","多镜头剧情与道具特写","剧情 短剧 重演 故事 表演 对白 画外音 原声 动作 关键帧 切镜 转场 道具 空镜 插镜 反打 手部 接触 多场景 长视频 ControlNet 夺还","有动作片用 drama，已有骨架用 cw-drama。guides 控制道具与场景，sound 选原声直通、节奏引导或新声音。见 wiki drama。"),
("cw-pose","按整段骨架生成长视频","动作 姿态 骨架 长视频 双人 controlnet 运动 跳舞 肢体 参考视频 context windows","原片用 motion-long 自动提取，已有骨架用 cw-pose。首图和两张肖像，完整动作先定形、窗口收尾。"),
("cw-story cw-keys cw-fl cw-i2v cw-t2v","连续长镜头","长视频 20秒 30秒 一镜到底 分镜 长片 舞蹈 芭蕾 context windows","五图分四段提示用 cw-story，共用一条提示用 cw-keys。首尾图、单图、纯文字各用 cw-fl、cw-i2v、cw-t2v。时长走 --seconds。"),
("image image-sakura image-awq","原创角色与场景底图","生图 动漫 插画 微细节 场景 概念图 赛璐璐 水墨","image 带微细节。平涂优先 image-sakura，指定 AWQ 用 image-awq。先写主体、位置和光源，再定材质。"),
("edit edit-sakura edit-awq","单图局部改稿","换装 场景 重绘 修图 人像 背景 风格迁移","image1 提供构图。先列保持不变的脸、机位及轮廓，再写一项改动。保持平面色块可选无微细节版本。"),
("duo","两图分工合成","人物 角色 双人 多人 合图 姿势 换场 身份 道具 数字资产","用 <Picture 1> 指定身份、体型和服装，用 <Picture 2> 指定道具、姿势或背景。写清左右及遮挡顺序。"),
("keys5 extend2","同一场景的关键姿态序列","关键帧 续画 五图 分镜 跳舞","从文字创建五图用 keys5，已有 image1 续两图用 extend2。各 prompt 按时间顺序描述定格，锁定服饰、画幅和地平线。"),
("krea","写实空间与灯光设计","写实 摄影 建筑 室内 夜景 产品 电影","先指定景别、消失点与主光方向，再写人物或产品材质。原型竖构图，转横向须同时调整两处画布。"),
("krea-ref krea-pair krea-trio","参考画风和布景迁移","画风 风格 风格迁移 参考图 多人 合影 写实 换景 场景","按素材数选一到三图。建议依次交代主体、环境、材质风格。多图条件共同生效，提示须明确各图职责。"),
("t2v t2v-awq t2v-20","纯文字短镜头","短视频 文生视频 空镜 转场 街景","可保持长镜，也可按信息变化切镜。默认 Sakura，指定 AWQ 选 t2v-awq，需无加速路线选 t2v-20。"),
("i2v i2v-portrait","锁定首帧后运动","图生视频 眨眼 呼吸 推镜 竖屏","image1 是起点。写主体运动方向、速度和运镜。竖画幅用 i2v-portrait。"),
("l2v","单尾帧收束","尾图 末帧 尾帧 l2va 终点","image1 只作尾图。由目标画面倒推起态。"),
("ref2 ref3","多图自由参考","雾灯 全参考 三图 双图 分镜 ref2va 短剧 道具 数字资产","双图用 ref2，三图用 ref3。按实际取材分配主体，镜头数量独立。"),
("identity","角色自由换镜","参考图 身份 一致性 动漫 运镜 重构","image1 提供身份和造型，镜头可以重新构图。明确保留特征和新景别。要从指定画面起步用 i2v。"),
("fl2v fl2v-portrait","两端定姿转场","首尾帧 变形 转身 过渡 竖屏","image1 起点，image2 终点。保证左右一致，说明过渡路径。竖屏用 fl2v-portrait。"),
("guide guide2","中间姿态约束","关键动作 抬手 跨步 行走 走路 转身 轨迹","image1、2 是首尾。image3 和可选 image4 依时间给转折姿势。多一个转折用 guide2。"),
("guide-audio","动作卡点","关键帧 节拍 音频 节奏 鞠躬","image1、2 为首尾，image3 为中间姿势。让 210.frame_idx 对准 audio1 的重拍，默认 36 帧。"),
("contact","手与道具接触","手部 交互 握持 拿杯子 拉椅子 坐下 受力 物体","固定机位和接触物。首尾之外四图分配给接近、接触、受力、放开。音效时间随锚点同步设计。"),
("pose-map","单独提取可复用骨架","controlnet 骨骼 姿态 动作 捕捉 SDPose RT-DETR","仅提取 video1 的人体骨架。相同动作跨造型使用时保存一次，后续不再检测。"),
("pose","单图动作迁移","controlnet 骨架 肢体 舞蹈 走路 脚步 手势 固定机位 单人","image1 给首图，video1 给轨迹。轻约束用 gentle，单人用 solo，舞步用 footwork。"),
("pose-cast","双人动作与身份控制","controlnet 骨架 肢体 双人 互动 走位 跳舞 锁脸","有动作原片和两张肖像时选用。image1 的站位与视频对齐，按画面左右分配肖像，固定机位。"),
("pose-replay pose-hd","骨架驱动换景重演","controlnet 骨架 复用 高清 双人 肢体 替换场景 声音","只有骨架用 pose-replay。还要原视频引导声音用 pose-hd，video1 取声、video2 给骨架。"),
("audio-i2v audio-fl","按声音引导短镜头","音频 音乐 节奏 配音 跟拍","audio1 引导音画，允许生成新声音。image1 是首帧，指定尾图 image2 时用 audio-fl。"),
("dialogue","保留指定对白原声","台词 对口型 口播 说话 配音 原声 口型","image1 定首帧。audio1 既引导生成也直接作为输出音轨。单说话人、短句、脸部无遮挡，另验嘴型。"),
("cut-master","镜头剪辑与完整母带","剪辑 重剪 插镜 配乐 原声 后期","按四个镜头的五段取帧表组合，末镜头取两段。audio1 使用完整配乐或对白。"),
("cut-foley","插镜与延迟音效","剪辑 重剪 音效 混音 拟音 后期","按 A→B→C→A 取画面。A 保留分段原声，B 抽取音效，以静音段控制延迟。")
]

LOOKS={
 "cel":("动画平涂","Clean tapered ink contours, flat local colors, two-tone cel shading, restrained highlights.","image-sakura","避免同时加微细节，保证运动时轮廓干净。"),
 "ink":("水墨留白","Ink wash on warm rice paper, broken dry-brush edges, pale distant washes, broad untouched negative space.","image-sakura","用空间层次控制浓淡，避免多余写实材质。"),
 "film":("电影夜景","Naturalistic cinematic photography, soft tungsten practical lights, cool shadows, gentle highlight roll-off.","krea","指定唯一主光方向，人物进出画时保持灯位。"),
 "studio":("棚拍产品","Studio product photography, broad softbox reflection, seamless neutral backdrop, crisp silhouette, soft contact shadow.","krea","写清产品外形和台面，转台镜头保持相机不动。"),
 "interior":("室内建筑","Architectural interior photography, straight vertical lines, balanced daylight, legible depth, natural material textures.","krea","指定消失点、窗位、前中后景，换角度时保留结构。"),
 "detail":("细节插画","Detailed illustration, delicate fabric weave, crisp material edges, subtle surface grain, addmicrodetails.","image","用于带微细节的 H3 图。纹理干扰脸部时先降微细节强度。")
}

def family(name):
    return next((row for row in FAMILIES if name in row[0].split()),(name,"旧任务兼容","","仅复现旧任务。"))

def find(cat,query):
    words=query.casefold().split()
    if len(words)==1 and words[0] in cat and cat[words[0]].get('legacy'):
        n=words[0]
        return [n+" "+cat[n]['title']]
    hits=[]
    extra={"cel":"动画 动漫 赛璐璐 平涂","ink":"水墨 国画","film":"夜景 电影","studio":"产品 静物 棚拍","interior":"室内 建筑","detail":"微细节 插画 纹理"}
    if words:
        if any(w in "人物资产 人物资产库 角色资产 角色资产库 服装拆解 配饰 试音 性格 声线 口音 三视图".split() for w in words):
            hits.append("人物资产试制 · wiki character-assets · 转面、服饰、性格、声音和回拍验证")
        if any(w in "灰 灰度 灰阶 灰白 灰度稿 灰白线稿 灰度稿上色 灰白线稿上色 灰度线稿 灰度线稿上色 灰度填色 灰阶上色 灰度上色 黑白上色 灰稿上色 保灰 素描 明度 grayscale grisaille yuv".split() for w in words):
            hits.append("灰度稿上色 · wiki grayscale · edit-awq 试色 / gray-color 保明暗")
        if all(w in "线稿上色 线稿 填色 上色 保线 平涂 色稿 动漫 参考配色 正片叠底 lineart coloring colorize" for w in words):
            hits.append("线稿上色 · wiki coloring · 单图 edit-awq / 配色参考 duo / 已对齐色层 reink · inkcheck")
        if all(w in "可视化站位 机位 调度 视线 资产管理 版本 分镜自动校验 核稿 雾灯 空座 board" for w in words):
            hits.append("站位、数字资产与分镜核稿 · wiki board · board 分镜.json --out 新目录")
        if all(w in "asset-action-late 人物 道具 物品 数字资产 机关 触发 按键 接触 保持 动画 短剧 关键词" for w in words):
            hits.append("人物操作道具并保持 · draft 任务.json asset-action 或 asset-action-late · wiki assets")
        if all(w in "动漫 长视频 动漫长视频流 短剧 分镜 剪接 资产 制作方法" for w in words):
            hits.append("多镜头制作与验收 · wiki production")
        for key,(label,_,base,_) in LOOKS.items():
            if all(w in ' '.join((key,label,extra[key])) for w in words):
                hits.append(label+" · "+base+" --look "+key)
    for names,title,tags,tip in FAMILIES:
        matched=[]
        for n in names.split():
            spec=cat[n]
            hay=" ".join([title,tags,n,spec["title"],*spec["models"]]).casefold()
            if all(w in hay for w in words):matched.append(n)
        if matched:hits.append(title+" · "+" / ".join(matched))
    return hits

def describe(name,spec):
    names,title,_,tip=family(name)
    return dict(name=name,purpose=title,choice=tip,variants=names.split(),card="references/cards/"+name+".md",**spec)
