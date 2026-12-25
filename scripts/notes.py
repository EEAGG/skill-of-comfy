"""Per-field help shared by exported API graphs and workflow cards."""
HELP={
 'step':'4 步采样中的分界。2+2 或 3+1，前段完整 ControlNet，余下由窗口接续，不重加噪声。',
 'width':'画布宽度 px。H3 视频按 32 对齐，同步同图其他画布。',
 'height':'画布高度 px。保持参考构图比例，面积增加会提高显存需求。',
 'seed':'实际采样种子。由计划 seed 派生，显式覆盖可固定此节点。',
 'noise_seed':'初始噪声种子。由计划 seed 派生，比较参数时固定。',
 'steps':'采样步数。Turbo 保持标定步数，无加速版从本图默认值开始。',
 'scheduler':'噪声调度。保留 simple 与当前采样器配对，变更后需独立评估。',
 'sampler_name':'采样器。图片用 euler，H3 视频用 res_multistep。避免同时换调度。',
 'cfg':'提示引导系数。先用 1，偏题先改提示，过高时检查色块和轮廓。',
 'denoise':'去噪比例 0–1。新噪声起步保持 1，降低可能留下噪点。',
 'fps':'输出帧率。H3 以 24 fps 设计，只改封装会改变速度和音画同步。',
 'length':'生成帧数。H3 按 17k+5 对齐。长镜头用 --seconds 同步裁帧和音轨。',
 'frame_idx':'图像锚点，从 0 开始。增加会推迟姿态，按时间递增。',
 'duration':'音频时长，秒。与对应画面帧数 ÷ 24 对齐。',
 'start_index':'取声起点，秒。增加向后取，检查结尾不越界。',
 'batch_index':'首个保留帧，从 0 开始。与取帧数之和不能超过源长。',
 'batch_size':'图像批量固定 1，每个输出端交付一个文件。多版本分步骤生成。',
 'strength':'姿态约束。偏离时每次加 0.05，僵硬时减 0.05。先在历史 0.70–0.85 附近调。',
 'start_percent':'控制起点，按采样进度 0–1。增大会放松早期构图约束。',
 'end_percent':'控制终点，须晚于起点。调低会较早放开细节，可能漂移。',
 'ref_image_size':'参考图缩放策略。match 以目标画布为基准，优先使输入比例一致。',
 'threshold':'人物检测阈值 0–1。漏人小幅降低，误检则升高。与关键点阈值分开调。',
 'max_detections':'每帧人物检测上限。独舞 1，双人 2。无法保证跨帧身份跟踪。',
 'draw_body':'绘制躯干与四肢。肢体迁移开启。',
 'draw_hands':'绘制手部关键点。近景开启，手太小或误检抖动时关闭。',
 'draw_face':'绘制脸部点。表情冲突或远景噪点多时关闭。',
 'draw_head':'绘制头部。转头动作保留。',
 'draw_feet':'绘制脚部。足部完整入镜的舞步开启。',
 'stick_width':'骨架线宽 px。远景太细可加 1，相邻手臂粘连时减 1。',
 'face_point_size':'面部点大小 px。小脸出现团块时减小。',
 'score_threshold':'关键点阈值 0–1。断点多时减 0.05，漂点多时加 0.05。',
 'upscale_method':'骨架插值。默认 bilinear，改变方法后检查细线。',
 'crop':'骨架裁切。center 可能裁掉边缘，先留足头脚空间。',
 'base_shift':'Krea2 小画幅调度偏移基准。先保留默认，与 max_shift 成对使用。',
 'max_shift':'Krea2 大画幅调度上界。改分辨率先匹配两处尺寸，保持此值。',
 'reference_latents_method':'参考潜变量的时间索引方式。沿用原图，避免破坏多图条件。',
 'context_length':'窗口帧数。124 是实跑基线，增大会提高峰值显存。按 17k+5 设置。',
 'context_overlap':'重叠帧数，17k+5 且小于窗口。增加会带来更多重复计算。',
 'carry_frames':'继承帧数。按 17k+5，保持 5 起步。增加时留意动作拖滞。',
 'sequential_steps':'顺序采样步数。余下步数联合处理，不能大于总步数。',
 'fuse_method':'窗口融合方式。保留实跑的 pyramid，换法需观察过渡区。',
 'format.codec.encoding.crf':'视频编码质量。降低数字通常更清晰，文件更大。不会改善生成内容。',
 'volume':'增益 dB。数值更负则更轻，叠加后留出峰值余量。'
}
def hint(node,key):
    if node["class_type"]=="Morphology":return "闭运算核宽，奇数。按原稿线宽和细节调整。"
    if node["class_type"]=="ImageBlend":
        return "原稿叠线强度 0–1" if node["inputs"]["blend_mode"]=="multiply" else "色层去细暗线程度 0–1，0 保留原始底色。"
    cls=node['class_type']
    if cls=='SolidMask':return ('整张画布' if node['inputs']['value']==0 else '改动矩形')+'的尺寸 px。'
    if cls=='MaskComposite':return '矩形左上角相对画布原点的像素偏移。'
    if cls=='FeatherMask':return '从该边向内羽化的像素数，0 为硬边。'
    if key=='scheduler' and node['inputs'][key]=='beta':return '角色设定图用 beta，配合 er_sde 和无 Turbo 的 Ref2VA。'
    if key=='sampler_name' and node['inputs'][key]=='er_sde':return '角色设定图用 er_sde，先保持 beta 和 10 步。'
    if key=='strength_model':
        lora=node['inputs']['lora_name'].lower()
        if 'turbo' in lora:return '加速 LoRA 保持 1，与文件名指定步数配套。20 步版需移除并重接模型。'
        if 'style_reference' in lora:return '风格参考强度。0.88 起步，过度照搬参考时下调 0.05。'
        return '微细节强度。0.8 起步，皮肤或平涂纹理过重时减 0.1。'
    if cls=='ImageFromBatch' and key=='length':return '连续保留的画面帧数。所有保留帧之和与音轨时长对齐。'
    if cls=='EmptyAudio' and key=='duration':return '音效前留白秒数，增加会延后音效。'
    if cls=='SDPoseKeypointExtractor' and key=='batch_size':return '检测每批帧数。4 起步，显存紧张降至 2 或 1，不改变总帧数。'
    if key=='frame_idx' and 'audio' in node['inputs']:return '音频引导起始帧。0 从片头开始，若共用首图锚点则保持 0。'
    return HELP[key]

def annotate(name,g,spec,purpose,choice):
    for field in spec['params']:
        i,k=field.split('.',1)
        node=g[i]
        text=hint(node,k)
        if name=="gray-color":
            text="原稿明暗权重 0–1，1 取原稿 Y。" if i=="5" else "色彩强度 0–1，0 为灰阶，1 取彩稿色度。"
        node.setdefault('_meta',{}).setdefault('parameters',{})[k]=text
    for slot,field in spec['inputs'].items():
        i,k=field.split('.',1)
        g[i].setdefault('_meta',{}).setdefault('slots',{})[slot]=k
    for slot,(i,_) in spec['outputs'].items():
        g[i].setdefault('_meta',{}).update(title=name+' '+slot+' · '+purpose,usage=choice+' '+spec.get('note',''))
    return g
