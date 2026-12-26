# 站位、资产和分镜的离线工作台

要迁移生成的原生草稿，用 `adapt 目录/plan.json 目录/tela.json --encoder sakura`，再按 [Mie-Tela](mie-tela.md) 核对路由。

本页命令从技能根目录运行，项目和输出建议放在库外。示例中的相对输出目录可换为新路径。工具只在需要复用、比较或交接时启用。直接审文本也可参照下方的判断。只有草图时先画，只有素材时先盘点。不要为通过检查虚构文件或把推测写成锁定条件。

先看[站位](staging.md)、[资产版本](continuity.md)、[逐镜核稿](shots.md)中最相关的一项。用 [story](story.md) 处理改编，用 [H3](h3.md) 对接编码器。分镜项目与执行任务各自保存，原来的 draft、plan 和 review 仍可独立使用。

快速试用无图项目看[《空座》示例](board-examples.md)。只画场面可从下一节的小例子开始。需要可执行的任务时跳到“从分镜进入本技能的制作流程”。改稿时查“按风险选字段”和“处理结果”。

## 从一个关系开始

例如只想讨论调解人能不能看见门。把以下内容存成 UTF-8 的 scene.json 即可出图。其他对象可先登记，按需在页面加入。

```json
{
  "objects": [
    {"id":"A","name":"调解人","kind":"actor"},
    {"id":"D","name":"门","kind":"set"},
    {"id":"C","name":"机位","kind":"camera"}
  ],
  "stages": [{"id":"room","note":"门位待勘景","nodes":[
    {"id":"A","x":25,"y":45,"look":"D","pose":"坐"},
    {"id":"D","x":80,"y":25},
    {"id":"C","x":50,"y":85,"angle":270}
  ]}]
}
```

用 [comfy.cmd](../comfy.cmd) 运行[分镜检查](../scripts/board.py)。每次输出用新目录。无 --out 只在终端报告。页面由[模板](../assets/board/template.html)填充，打开生成后的 board.html。

```powershell
.\comfy.cmd board scene.json --out scene-v1
.\comfy.cmd board assets/board/fog-board.json --out fog-plan
.\comfy.cmd board assets/board/fog-board.json --media "参考图" --embed --prompts --out fog-proof
.\comfy.cmd board h3-project.json --previous assets/board/fog-board.json --media "参考图" --compare fog-proof --out fog-review
```

第二行不需要图片。后两行替换为实际媒体根目录，示例用《雾灯实验/H3双方案实拍/参考图》。--embed 把登记的 PNG、JPEG 和 WebP 原文件嵌入 HTML，包含未挂载图。外发前检查内容与授权。默认只写项目数据和报告，仍含对白与文件名。

- 拖动、调朝向和姿态、选视线、编辑场面说明。图左上为原点，x 向右、y 向下，范围 0 到 100。朝右为 0°，顺时针增加。多张图需要共用站位时，在对应 stages 条目写相同的 layout 名。共用现场的同一非机位对象坐标不一致会提示复核，允许有意走位，不自动同步。横向排序按图上第一台机位的前方投影估算。扇区示意方向，不能据此判断焦距、可见性、遮挡或真实距离。
- 在数字资产页查看文件、来源、下游与本段标签。编辑版本、用途或状态后导出项目 JSON。改图另存新版文件，再同步登记路径、摘要和涉及的段。改版本名不会改变图片。
- 页面校验为运行时快照。导出的 JSON 保留原正文和修改标记，交给本技能复审或按第四行复跑。--previous 比较同 ID 的站位、图注、文件记录和段内映射。同序号镜头改了正文却沿用原节拍时提醒重读，不解释文字含义。--compare 逐段对照目录里的 H3-段号.txt，忽略首尾空白。两者可独立用。确认受影响镜头后清除对应 changed，以新项目作为下一轮基线。没有自动回写或云同步。

## 从分镜进入本技能的制作流程

```powershell
.\comfy.cmd board assets/board/empty-seat.json --out ..\seat-v1 --draft
.\comfy.cmd plan ..\seat-v1\plan.json --preview
```

《空座》无图，可完整离线试用。生成草稿仅读本地文件。--draft 会在新目录生成 plan.json，传递段号、镜头、帧数、keep、声音和审片问题。每镜 check 进入 h3.checks。可在 take 上写原生 cues 和 review，语法见 [wiki h3](h3.md)。预览中的最终分支与剪辑表才是执行依据。--prompts 独立导出分镜文本，固定背景策略等后续处理会影响实际编码器文本。

有图时先按[素材清单](planning.md)用 inventory 盘点、查看每项、分配角色、用 routes 比选并填写 choice。用 stage 暂存本版选中的输入，随后运行例如下列两行。

```powershell
.\comfy.cmd board assets/board/fog-board.json --media "参考图" --inventory sources.json --draft --out ..\fog-task
.\comfy.cmd plan ..\fog-task\plan.json --preview
```

--media 指向原素材根目录。--draft 按摘要匹配本机 input 内同名或 stage 暂存的文件，核对分支接线与实际素材清单，不会自动复制原件。分镜文件的 role 是自由用途说明。inventory 的 role 按 [planning](planning.md) 选枚举，例如剧情中同一张图用作开场时选 keyframe，自由参考时选 reference。只供核对的结果图可登记为 support 并说明理由。缺清单的多输入草稿会保留 blocks_submit，提交前需补齐。audit.json 的 draft 节点列出工作流、剪辑范围及素材核对结果。

| 编码器输入 | 草稿起点 |
|---|---|
| T2VA、I2VA、L2VA、FL2VA | t2v、i2v、[l2v](cards/l2v.md)、fl2v |
| Ref2VA 单图、双图、三图 | identity、[ref2](cards/ref2.md)、[ref3](cards/ref3.md) |

这是有对应模板时的起点。需要分窗、姿态、更多参考、额外声轨或引导时先只导出分镜，用 [compose](compose.md) 选图，不删素材凑端口。画幅和采样默认沿用所选模板。需要统一尺寸时在分镜项目顶层指定 size，如 [576,320]，宽高均按 32 对齐。delivery.clips 只声明剪辑范围。要看片或交付继续走 [production](production.md) 和 [review](review.md)，实际裁切后用 cutcheck 核事件。board 不执行渲染或签发验收。

## 按风险选字段

对照[完整三镜实例](../assets/board/fog-board.json)。顶层五组都是数组，按组内唯一 id 引用，可按需省略整组。title 和 note 说明项目与假设。

| 数据 | 怎么填 | 能回答的问题 |
|---|---|---|
| objects | name、kind（actor、prop、set、camera 等）、anchor 保持项 | 多份文件指向的是谁，谁换装后仍是同一人 |
| files | file 相对路径、rev、role、state、objects 对象 ID 列表、parents 直接来源文件 ID 列表、可选 sha256 | 这版从哪里来，改它会牵动哪些段。未知来源留空，缺文件可先登记需求 |
| stages | name、note、nodes，每个点用对象 id 和 x、y，可选 angle、pose、look 目标 ID | 现场谁在场，从哪个方向看 |
| beats | name 说明可被看到或听到的事件。可选 optional 允许省略、repeat 允许复现、count 精确出现次数 | 哪个镜头负责传递信息。只在已有约定时填 count，它优先于前两项 |
| takes | 沿用[五模式计划](board-examples.md)。逐段写 id、mode、frames、shots、sound 和 music。assets 按 Picture、Video、Audio 分组列出相对路径。Ref2VA 另填 subject_definitions、summary、retention_analysis、style。原生工作流按 24 fps、17k+5 帧、keep 左闭右开。id 用 1–60 位英文数字、下划线或连字符 | 一次生成含哪些镜头，最终保留哪部分 |

一份检查计划按一条剪辑路线排列。A 分段和 B 整段分开跑，避免把备选片相加。其他工作流可只使用场面和资产模块。登记了 takes 就按本库原生编译规则检查。

- 段内 assets 的列表顺序决定端口。bindings 将完整标签如 `<Picture 2>` 对到文件 ID，省略时按路径唯一匹配。Ref2VA 可用 subjects 将 `<Subject 1>` 对到对象 ID。定义行仍要写明取材的图片或视频。同一张图可支持多主体，同一主体可参考多张图。
- shots 每镜必填 ms 和 body。可加 stage 图号、visible 重点画内对象、intent 观看意图、check 留给审片者的问题、beats 节拍 ID 列表。in 和 out 是同名状态键到值的映射，如 `{"信封.持有者":"乙"}`。仅比较有记录的值，省略时间或倒叙可用 transition 解释入镜变化。切换时空时为不同支线分开命名状态键，避免混记。
- 需要逐字核对时，从已确认原稿独立录入 lines，例如 `[{"speaker":"S1","text":"别开门。"}]`。空数组锁定无对白，省略则不做逐镜原句比对。按镜内每个 `<d>` 前最近的 (S1) 等标记配对，多人同说写 S1,S2。跨镜台词按实际标签分段保留控制符。只锁全片原句顺序而允许移镜时，在顶层用同格式的 locked_lines 代替逐镜 lines。按对白标签逐条比对，可查整镜删除导致的漏词。复杂旁白或标记含混时回看原稿，工具不判断口型或声线。
- 需要固定节奏时才加段级 locked_ms（含 0 的段内起点毫秒数组）、全片 target_frames（保留帧总和）、locked_order（按镜头顺序展开的节拍 ID 列表，可重复）。锁定值来自交付约定，不能从待校稿反推一份再声称已对过原稿。

## 处理结果

audit.json 中 issues 定位问题，coverage 统计认领，assets 列直接和间接影响，slots 列计划顺序，shots 保留可回读的镜头信息。

- error 退出 1。处理无效引用、来源成环、挂载文件缺失或摘要冲突、显式约定不符。结构无法读取、参数或路径无效退出 2。能生成报告的错误会保留页面，阻止本次 --prompts 和 --draft 导出。
- review 单独出现时退出 0。检查未认领或重复事件、状态跳变、变更传播、主体与画内登记差异。说明理由或修订，允许保留有意选择。未给 --media 不查文件。带素材用 --prompts 或 --draft 时需要 --media。
- 通过只说明已登记条件之间相容。节拍登记一次“两声短笛”不代表真的响两声。把 intent 与正文并排读，再按[实测与剪辑](measured-edit.md)核对接线、真实源帧、声音和成片。
