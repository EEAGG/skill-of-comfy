# H3 与 ComfyUI-Mie-Tela

## 选用方式

本机 H3-Dual 在 8188 上运行。ComfyUI-Mie-Tela 0.27.0 从 ComfyUI 作业调用 C 盘 Tela 0.5.26，使用 D 盘共享模型。无需另开 8080 服务。`status` 查实例，`node MieTelaH3Models` 查实时节点。核对 `custom_whitelist` 只有 `ComfyUI-Mie-Tela`。运行时路径和版本需在插件内检查，节点定义不能证明实际运行时版本。

用户点名 Mie-Tela、Tela 引擎或 Tela NVFP4 时明确选该后端。旧计划与普通 `draft` 沿用原生。以下命令从技能目录调用，计划另存到项目。先选路线，再写提示与素材。

```powershell
.\comfy.cmd mie
.\comfy.cmd mie guide
.\comfy.cmd draft ..\lake.json i2v --backend mie-tela --encoder sakura --precision auto --residency release
.\comfy.cmd adapt ..\native.json ..\tela.json --encoder sakura
.\comfy.cmd plan ..\lake.json --preview
.\comfy.cmd plan ..\lake.json --live --preview
```

`adapt` 读取原生草稿或 board 产出的 plan.json，另建计划，保留 seed、素材、交付和审片条件。混合链只转换兼容步骤，逐步列出 routing。没有可转步骤时拒绝。已使用插件的计划可直接改副本。修订已有成片先用 `revise` 继承反馈。不要改已提交文件。

按 `params 模板` 的原生编号填写 `set`。计划依旧按原生模板组织 `in`、`h3` 和前步引用。`h3.branches` 显示提示来源，`mie_tela` 显示实际 checkpoint、text_encoder、采样器编号、步数、锁帧、pins 和音频模式。`--live` 在运行实例上检查节点来源、端口、选项与模型列表。所有多素材任务继续用 `inventory`、`routes`、`--inventory`。修完 blocks_submit 并确认用户要渲染后执行 `plan 文件 --submit`。中断先查 history，再 `--resume`。提交图保存在 `文件.dsh/步骤.api.json`。改引擎或替换同名权重后用 `--no-reuse`，继续用 report、review 核对成片。

## 每步设置

```json
{
  "backend": "mie-tela",
  "tela": {"precision":"auto", "encoder":"sakura", "vram":"auto", "residency":"release"}
}
```

- `--precision auto` 普通采样选 Tela NVFP4，ControlNet 用剪枝 INT8。可指定 `nvfp4` 或 `int8`。若明确要求 NVFP4，姿态控制会报错，需另选路线。
- `--encoder template` 保持模板，`sakura` 选 qwen3vl_32b_minimax_h3_sakura_uncensored_nvfp4.safetensors，`awq` 选 qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors。主模型量化与编码器独立。视频 VAE 用 INT8 ConvRot，音频 VAE 用 FP32，图像 VAE 用 FP16。
- `--vram` 可选 auto、6gb、8gb、12gb、16gb、24gb、32gb。`--residency auto` 交给引擎，`release` 在任务后释放。预算不保证一定装得下。遇到 0.5.26 解码阶段内存预留错误，先记 prompt ID、日志和资源使用，检查是否已有成片。须获授权再对照 0.5.25，保持种子、模型、分辨率和声音设置不变。

## 兼容配方

| 原配方 | 图中接线与检查点 |
|---|---|
| image、image-sakura、image-awq、edit、edit-sakura、edit-awq、duo、keys5、extend2 | Image Options 与 Image V2。保留多图顺序、逐张种子、LoRA、前步图片和所有保存口。限 cfg 与 denoise 为 1，scheduler 为 simple。 |
| t2v、t2v-awq、t2v-20、t2v-30s、i2v、i2v-portrait、l2v、fl2v、fl2v-portrait、segment、ending | FL2VA V2，保留首尾帧、原裁切和各自的音轨策略。fl2v 输出静音。 |
| ref2、ref3、identity、character-sheet | Ref2VA V2，多图按接线顺序编号。match 使用插件 auto，max 按图设置。角色页两次采样，第二排继续引用第一排，保留 11 个输出。 |
| guide、guide2、contact、guide-audio | 转 Ref2VA。首尾图同时给 Picture 1、2 和锁帧，中间图按从零开始的帧号串联 Frame Pins。中间图不占 Picture 编号。保留原提示格式。 |
| audio-i2v、audio-fl、contact | 转 Ref2VA。音频从帧 0 作为 reference_audio 影响新声轨。检查同步与音色。 |
| dialogue、guide-audio | 分别用 FL2VA 和 Ref2VA。source_audio 配 forced，写片继续直通原声。检查时长与口型。 |
| pose、pose-hd、pose-cast、pose-replay | 骨架提取和缩放沿用 Comfy，ControlNet Settings 接入 Ref2VA，保留强度和作用区间。pose 与 pose-cast 另存无声骨架。motion_audio 为 false 只关闭源音频引导。 |
| cw-i2v、cw-t2v、cw-fl、cw-keys | 单提示词 Window Settings。后两项转 Ref2VA。沿用窗口长度、重叠与 carry，用 pin 融合。20 秒取 480 帧，潜空间 481 帧，末图钉在 479。窗口时间表仅用于规划，逐帧核查实际接缝。 |

视频统一以 24 fps 规划，按 17k+5 创建 AV latent。插件采样器的图像口 2、音频口 1 接回原输出链，视频和音频 shift 分别为 6 和 3。FL2VA 转 Ref2VA 时将 FL Turbo 8 步改为 Ref Turbo 4 步，无 Turbo 的保留原步数。转换改变模型与条件，不能用同种子推断画质一致。检查主体、动作落点、切镜和声画同步。禁止静默忽略自定义原生融合方式。

## 需要拆分或混合执行的任务

```powershell
.\comfy.cmd draft ..\hybrid.json 20s --backend mie-tela
.\comfy.cmd draft ..\pins.json keys5 cw-keys --seconds 20 --size 576x320 --backend mie-tela
.\comfy.cmd draft ..\cast.json character-sheet ref3 --backend mie-tela
.\comfy.cmd draft ..\motion.json motion-reuse --backend mie-tela
.\comfy.cmd draft ..\action.json asset-action-late --backend mie-tela
```

- 多提示词与姿态长窗见[分段续接](mie-segments.md)。`20s` 的两步均可用插件。`cw-character`、`cw-pose`、`cw-drama` 及对应组合链用 `--segments` 显式选择实验路线。角色和剧情要求精确复现时保留原生。
- 仅需一条视频提示时可用 `keys5 cw-keys` 自动接五张图，或用 `character-sheet ref3` 接两排与四分之三视图。
- `cast-talk`、`asset-action`、`asset-action-late` 可整链选择插件。`style-motion` 保留 Krea 构图。gray-color、reink、patch、krea、krea-ref、krea-pair、krea-trio、join4、cut-master、cut-foley、pose-map 这 11 项沿用原节点。

## 独立 API 与插件专有功能

```powershell
.\comfy.cmd export guide ..\guide.api.json --backend mie-tela --encoder sakura
.\comfy.cmd run ..\filled.api.json --mie-tela --live
```

导出 Comfy API JSON，按返回的 fill 填满所有双花括号，包含保存前缀。文件名用共享 input 下的相对名，prompt 要填完整提示。此时按导出图实际编号改参数。`run --mie-tela` 仅允许本地原生与该插件节点，执行加 `--submit --wait 900`。裸图没有计划中的素材、提示装配与交付审片保证。`--native-only` 排除所有插件。

需 RefMod、潜变量历史续接、独立二采或画布掩码时查插件目录 README_CN.md 与 example_workflows。用 `node MieTelaSegmentSamplerV1` 核对本机端口。续接时对齐历史帧与下一段画布并在拼接时裁重叠，不能把 Frame Pins 直接接到有历史的采样。ControlNet 与 H3 Canvas 分开使用。这些扩展需独立接图与验证。
