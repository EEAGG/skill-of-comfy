# 组合与执行

多个独立视频步骤拼接时请指定 --sequence。总时长、剪辑区间、修订缓存、用户反馈及后期文件验收见[制作与交付](production.md)。

[drama](drama.md) 自动连接 pose-map 与 cw-drama。已有骨架只做 cw-drama。guides 的 image 和首图一样可引用较早步骤的图片，例如 `@still.out1`。

下列命令均接在本技能的 `comfy.cmd` 后。多份外部素材先做[清单和候选比较](planning.md)，示例中的 draft 命令相应加 `--inventory 素材.json`。步骤之间的引用不计为外部素材。文件名用新名称。命令不会覆盖已有草稿或导出文件。

连续长镜头先看 [Context Windows 制作步骤](20s.md)。从头创作五图四动作使用 `draft film.json 20s`，脚本自动连接 keys5 和 cw-story。

## 快速组合

- `draft take.json motion-long` 从动作原片提取整段骨架后接 cw-pose。已有骨架直接用 cw-pose。自动匹配 24 fps 原片帧数。见 [动作长视频](pose-long.md)。

- `draft move.json motion-reuse` 自动接 pose-map → pose-replay。已有骨架则直接走后者。详见 [动作](motion.md)。
- `draft look.json style-motion --preset solo --look film` 或 `draft talk.json cast-talk` 自动连接场景与动作、双图与对白，见 [美术](styles.md)。
- 普通多步骤 draft 只生成插槽，由你填写引用。每步可选 look、preset、set。preset 先选结构和预设值，set 最后覆盖。用 `params 名称` 查该图实际键、模型组合及微调建议。布尔值写 true 或 false。
- 提交一次即可。脚本会检查真实媒体、引用类型、已知骨架端口、引导帧顺序、加速步数、画布和剪辑范围。跨步骤先查已知条件，得到真实输出后按文件复核，串行执行。外部文件的画面语义仍需辨认。

## 从图片生成短镜头

用 `draft shot.json image i2v` 取结构，填写空字段。以下是可以提交的完整计划。第一步用 Sakura 生成图片，第二步采用 AWQ 单首帧视频模板。如果用户要求所有阶段使用同一编码器，先用 show 核对。

```json
{
  "seed": 812301,
  "steps": [
    {"id":"still","use":"image","in":{"prompt1":"A red paper boat on a quiet lake at sunrise, clean ink lines, addmicrodetails"},"set":{"5.width":1408,"5.height":832}},
    {"id":"motion","use":"i2v","in":{"image1":"@still.out1","prompt1":"A static wide shot frames the red paper boat from <Picture 1>. The boat drifts forward and sends soft ripples outward."},
     "h3":{"overall_soundscape":"Water laps quietly at the shore.","non_diegetic_music":"N/A","cues":[],"checks":["纸船始终为一只"],"review":"sample"}}
  ]
}
```

- `id` 用英文字母、数字、下划线、短横线。步骤按数组顺序串行，引用只能指向前一步或更早步骤。图片接图片，视频接视频。
- `use` 是模板名，`in` 必须填全 show 的 inputs。外部媒体用 `stage 文件1 文件2` 复制到共享 input，按返回顺序填相对文件名。已在 input 内的素材可用相对路径。不要复用旧项目的路径或假设有固定计数后缀。
- `set` 可省略。仅用 show 返回的 params 键，如 `7.steps`。按模板保留数值类型。每个采样节点从计划种子自动派生不同种子，可用 set 指定节点的实际种子。
- `plan shot.json` 离线检查媒体、连线、参数和阶段引用。`plan shot.json --live` 对已启动实例预检节点、模型选项和必填字段。两者均不入队。`--submit` 自带在线检查，无需重复调用。运行时会再次检查前序输出和实际路径。
- `plan shot.json --submit` 每步最多等待 5400 秒。可加 `--wait 600` 缩短单次等待。状态和每一步 API 图保存在相邻的 shot.json.dsh 目录。历史结果用 prompt_id 定位，媒体交接使用实际输出清单。
- `plan shot.json --resume` 只接续原计划。成功步骤不重做，已有 ID 只查询。unknown 表示服务丢失记录或提交不明，先确认原输出和队列，不能盲目重发。若确实失败，用新文件只重建失败和后续步骤，已成功文件经 stage 接入。主动要求新版本时另建计划。

视频生成成功后按[验收与修订](review.md)核对实际画面、声音和转场。已生成的成片发现缺陷时使用 revise，保留原验收范围。仅技术执行失败、没有成片可验收时，按上面的续跑说明处理。

## 需要改变节点或接线

`export cw-story my.api.json` 导出带占位符和 _meta 字段说明的节点图。替换所有双花括号字段，输出前缀用本次独有相对路径，更新种子。每条连接写成 ["来源节点ID",输出序号]。例如去掉微细节时，把 21.model 从 6 改接 5 再移除 6。保持 BasicScheduler 和 BasicGuider 都连接窗口节点 21。改变模型组合后标为新组合。

用 `run my.api.json --live` 预检，`run my.api.json --submit --wait 3600` 执行并等待。省略 --wait 只返回任务 ID。可用 `wait 完整ID` 或 `run my.api.json --resume --wait 3600`。自定义图由 Agent 自行组合和衔接。画布 JSON 需先转 API 图。缺节点信息只查 `node 类名`，缺同类模板再用 `workflows 关键词` 或 `history 完整ID --export 新文件`。

## 保留新经验

成功并验收后保留计划、实际 API 图、任务 ID 和媒体元数据。需要扩充全局库时，先剥离私人提示和路径，把输入改成 {{prompt1}}、{{image1}}，输出前缀改成 {{out1}}。在 assets 新增独立图，在 references/catalog.json 新增同名卡片，记录来源、适配差异、插槽、参数和模型。更新 scripts/library.py 中对应的用途和 references/cards 下的模板卡。新结构先做在线预检，再根据实际成功记录标注验证范围。不要把一次失败的试验覆盖到基线上。
