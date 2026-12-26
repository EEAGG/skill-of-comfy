# 模型搭配与选择

插件精度、编码器与 ControlNet 组合见 [Mie-Tela](mie-tela.md)。原生模板的权重列表只描述转换前的模型。

多镜头剧情用 [cw-drama](cards/cw-drama.md)，沿用 REF2VA 与双分支采样，追加画面和声音条件。

以下基于本机历史产物和 H3-Dual 0.49.2。show 模板名返回完整依赖、来源及参数。用户已指定组合时优先匹配对应模板。缺少完全相符的模板时，沿用最接近的图并只改变必要部分，说明改动，预检差异。不要单凭权重文件名或键名判断推理效果。

## H3 Image

- 扩散模型 minimax_h3_image_pruned_int8_convrot.safetensors，搭配 minimax_h3_image_vae_fp16.safetensors。CLIPLoader 类型 minimax。
- Sakura 是 qwen3vl_32b_minimax_h3_sakura_uncensored_nvfp4.safetensors。AWQ 是 qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors。两者均有独立生图和编辑成功样例。使用完整权重，不加载 _sources 中的分片。
- image、edit、keys5 和 extend2 使用 Sakura 加 AddMicroDetails_MiniMaxH3_v1.safetensors，强度 0.8。可在提示词中加 addmicrodetails。未要求微细节时可直接采用 image-sakura、image-awq 及相应 edit 版本。
- 常用 6 步、CFG 1、euler、simple。MiniMaxH3ImageConditioning 第 0 个输出为正条件，第 1 个为 latent。参考图沿 images.image_1 进入，保留 VAE。keys5 让多个姿态共用加载器。

## H3 FL2VA

- minimax_h3_fl2va_pruned_int8_convrot.safetensors 用于文生、首帧或首尾帧生成。视频 VAE 为 minimax_h3_video_vae_int8_convrot.safetensors，音频 VAE 为 minimax_h3_audio_vae_fp32.safetensors。
- 常用 minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors 强度 1，8 步、simple、res_multistep。长视频 cw-* 及短片 fl2v 在 Turbo 后接 AddMicroDetails 0.8。不要再叠加第二份同名 LoRA。
- 连续长视频用 cw-*，统一采用 Sakura。第一选择是 [Context Windows](20s.md)，根据素材选单提示、首尾帧或五姿态四提示。仅有短片需求时 t2v 用 Sakura，t2v-awq、i2v、audio-fl 和 guide 用 AWQ。t2v-20 与 guide-audio 提供无 Turbo 的 20 步参考。音频引导与原始音轨直接复用是不同操作，有精确音频同步需求时需单独验收。
- 选择首尾帧图时，image1 对应 first_frame，image2 对应 last_frame。guide、guide2 增加中间姿态。audio-fl 增加声音锚点，guide-audio 同时加姿态和声音。

## H3 REF2VA

[角色设定与短片](character.md) 共用 AWQ、Ref2VA INT8 和视频 VAE。设定图用 er_sde、beta、10 步，无加速 LoRA。视频另接音频 VAE 和 REF2V Turbo 4step，使用 res_multistep、simple、4 步。

长动作使用 [cw-pose](pose-long.md)，ControlNet 先控制完整时间轴，窗口只做后续细化。REF2VA INT8 配 AWQ、视频和音频 VAE。identity 直接用参考图保持人物外观，允许重构镜头。pose 系列另接 Fun ControlNet Union。pose 和 pose-hd 默认 REF2V Turbo 1.0 与 4 步，pose-cast、pose-replay 和 pose-hd 的 base20 使用无 Turbo 20 步。均为 simple、res_multistep。检测由 RT-DETR 与 SDPose WholeBody 完成，pose-map 可独立运行，预制骨架省略检测。[输入角色及动作控制](motion.md)。

## 特殊组合

duo 用 H3 Image AWQ 合成双图。dialogue 用 FL2VA 加 8 步 Turbo，原始音频既作引导又送入 CreateVideo。contact 在首尾图之间增加四个手与道具的接触锚点，并加声音引导。cut-master 与 cut-foley 只处理已有媒体，不需要扩散模型。[美术与组合](styles.md)。

## 历史路线的适用边界

《雾灯》复核时 H3-Dual 的 UNETLoader 可见 MiniMax_H3_FL2VA_pruned_nvfp4.safetensors 和 MiniMax_H3_Ref2VA_pruned_nvfp4.safetensors。两者在原实验分别用于单镜和三镜。技能的 guide、guide2 默认采用 FL2VA INT8 ConvRot，已用相同资产另做四组配对。两轮文本和封装配置有差异，不宜据此比较量化优劣。

另一次使用 Tela 目录的 minimax-h3-image-nvfp4.safetensors 配 AWQ 时，原生 KSampler 报矩阵维度不匹配。同机 INT8 图像组合成功。此记录只适用于该组合。模型文件可见仅说明可选，节点来源、权重可加载性与生成质量需分别核对。按 `show 模板名` 和本机实时预检确认，不自动切换到历史权重或扩展加载器。

## Krea2

Krea2RedMix3.0-ComfyUI-nvfp4.safetensors 配合 qwen3vl_4b_fp8_scaled.safetensors、类型 krea2 和 qwen_image_vae.safetensors。krea 文生图使用 8 步。krea-ref、krea-pair、krea-trio 分别接 1、2、3 张图，搭配 krea2_style_reference.safetensors 0.88 和 TextEncodeQwenImageEditPlus，保留原图中的多参考处理。
