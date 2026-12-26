# 多步骤制作、成片时间轴与反馈

若从 [board](board.md) 生成任务，先根据 delivery.clips 核对保留范围。实拍后用[事件剪辑单](measured-edit.md)复核动作或对白有无被剪掉。

以下命令接在本技能目录的 comfy.cmd 后。多份原始素材先做[清单与选型](planning.md)。时间轴和交付检查适用于有视频报告的计划。图片步骤和仅供控制的骨架无需视频验收。

制作前按 [资产与镜头制作](assets.md) 确认角色、机位、道具状态与声音。双图动作的普通与延后起手方案见该页第 3 节。

## 先区分步骤和交付文件

- 一个主视频直接交付时，沿用普通计划。已在工作流内完成剪辑的主视频按剪辑输出检查。不要再把原片加到剪辑时长里。
- 多个独立视频步骤要组合成一条成片时，用 `draft film.json cw-t2v cw-t2v --seconds 20 --sequence p1,p2`。--seconds 对本例的每个分窗步骤生效。--sequence 声明后期剪辑顺序，**不会自动剪辑**。已经有计划时填写顶层 delivery。多个独立视频分别交付时，各自使用独立计划。
- 系列任务中的图片合成可以用 [patch](cards/patch.md)。`draft shot.json asset-action` 是双图合成、局部改稿、引导视频的组合。默认中间与结束状态引用同一张图，仅在目标状态需要保持时沿用。

完整使用两段各 20 秒的视频，交付时长为 40 秒。下面的例子以 24 fps 为例，第二段两端各裁 12 帧，两段重叠 24 帧，剪辑后共 912 帧即 38 秒。

```json
{
  "delivery": {
    "clips": ["p1", {"step":"p2","start":12,"end":468,"overlap":24}],
    "minimum_seconds": 30,
    "audio_required": true
  }
}
```

源帧范围含 start、不含 end，默认整段。overlap 是与前一段重叠的帧数，首段为零。仅支持同帧率且已知长度的片段。总时长按保留帧数之和减重叠计算，取清单与 delivery 中较高的时长下限。用户允许无声时才设 audio_required 为 false。`plan film.json --preview` 核对 delivery.clips 各段的 first 和 stop、总帧数和秒数。清单的 cuts 是成片帧号，分段的 cues 是各自局部帧号。

## 在实际交付文件上验收

```text
plan film.json --submit
report film.json
finalize film.json edited.mp4 --changed 150-170,480-490
review film.json --final
review film.json --final --extract targets
```

渲染完成后使用 state 中的原始视频路径完成计划内的剪辑。最终剪辑、重编码、调色、混音或修补结束后，才用 finalize 绑定实际成片。--changed 可选，填写这次需要复查的修改范围。交接处、已登记的变化、窗口边界、引导点和反馈帧会进入最终检查范围。每次绑定都会核对文件内容，已有相同文件的验收不会清空。替换文件后重新绑定。不要用分段验收结果代替整片检查。

按 [review](review.md) 逐项核实，绑定后每条 review 命令都用 --final。错帧数、必要声音缺失等技术错误不能用文字解除。片段本身发现缺陷可提前失败，无需假装审过其他片段。交付时用 `review film.json --final --release --output approved.mp4` 并核对 report 的 final.sha256 和实际路径。没有交付许可时仅做内部检查。

## 用户反馈和版本

```text
feedback film.json --id clock-color --check "表盘在窗边与室内均为深蓝色" --at 180-191
report film.json
revise film.json film-v2.json --hypothesis "窗边反光改变了表盘颜色"
```

每条用户反馈单独登记，使用稳定的英文、数字、下划线或短横线 ID。先查 `report film.json --brief`，按语义复用已有 ID。程序能拦截同一范围内仅大小写或空格不同的重复条件，无法识别所有同义表达。默认按已绑定成片的输出帧编号，指定 --step p1 时按该段局部帧号。无法定位时省略 --at。登记立即撤销当前交付资格。

同一 ID 对同一文件的补充只算一次。换成片后再反馈按不同文件摘要计数，旧记录没有摘要时按运行编号计数。重复出现时 `revise` 需要 `--strategy` 写明实质调整和验证方法。创建修订草稿后父计划又收到反馈时，从父计划重建。要求改变时用新 ID 显式替代旧要求，例如 `feedback film.json --id dial-gold --check "表盘改用金色" --supersedes clock-color`。只在用户确实改变要求时替代，保留旧记录。

报告从记录和当前候选的逐项验收推导状态。新反馈为 open，关联处理计划后为 in_progress，新片上的对应检查项为 pending_review，该项通过才为 resolved。再次出现或检查失败标记 regressed。被替代项列在完整报告的 superseded 中。换文件重新验收，单项解决不代表整片通过。

只需要修改后期时，保留渲染结果，在原计划上对新的成片重新 finalize。不能用重绑同一文件跳过反馈。若改变剪辑长度，用 `finalize film.json recut.mp4 --edit edit.json`。edit.json 仅放上例 delivery 内的对象，直接以 clips 为键，无需改动原计划或重复渲染。清单的显式切点需在新片范围内。若指定成片尺寸，在 delivery 内加入 `"size":[1920,1080]`。保留原先的最低时长、音轨和画布条件，按动作和剪辑重新定位复查帧。

## 独立补拍与项目归属

普通单计划无需建项目。多计划协作时以已提交的主计划为入口。主计划的 `revise` 草稿在提交时接替当前版本，旧计划仍可查阅。独立补拍保留自己的计划、渲染和检查记录，交付回到主计划。项目关系保存在计划旁的 .dsh 目录，保留原路径。

```text
project film.json
project film.json --link insertA insert.json --issue clock-color
plan insert.json --preview
plan insert.json --submit
finalize film.json cut-v2.mp4 --source insertA --changed 60-95
report film.json --brief
```

先准备独立草稿，再关联。已有单主输出的视频计划也可补登记来源，无法追溯执行提交前检查。非返修素材可省略 --issue。同一问题的补拍会比较已登记的生成图。已有两次尝试或重复反馈时，关联时加 `--strategy "改用侧面机位并检查刻度可读性"`，只换随机种子会被拦截。未提交的草稿可以用原别名和路径重新关联，更新策略或同步新反馈。没有新假设时先停止。

局部合成、叠加素材可重复指定 --source，记录参与计划、运行、路径及摘要，不增加总时长。实际插入时间轴时直接把别名写入 edit.json 的 clips。绑定后源文件缺失或内容变化会使验收失效。程序核对登记关系与文件内容，不能从成片自动证明剪辑时使用了某个源。不要把同目录的无关任务归到本项目。

## 变速、插帧与复帧

后期改变时长、帧率或剪辑结构时，给 `finalize film.json cut.mp4 --edit edit.json --changed 24-32` 提供实际输出帧范围。以下示例将两段 24 fps 素材各取 24 帧，转为 48 fps，第二段与第一段重叠 8 个输出帧，共 88 帧。

```json
{
  "fps":48,
  "clips":[
    {"step":"insertA","end":24,"output_frames":48,"method":"interpolate"},
    {"step":"p1","end":24,"output_frames":48,"method":"repeat","overlap":8}
  ]
}
```

仅后期 --edit 接受这些扩展字段。start、end 用源帧，overlap、output_frames、cuts、--changed 用输出帧。帧率或长度改变时填写 output_frames 和 method，可选 repeat、interpolate、retime、mixed。原速原帧率默认 native。脚本按片段比例映射引导和复查点，非线性变化应拆段或用 --changed 补齐关键位置。原有显式切点需在 edit.json 的 cuts 重列。原成片有反馈帧且帧数或帧率变化时，必须用 --changed 标出新的复查范围。

复核 timeline 的源帧率、处理方式与 final 的实测帧率、帧数和秒数。处理方式来自剪辑声明。cadence 统计相邻缩略图近似静止的次数和起始帧奇偶分布，静景也会增加计数，不能据此断言补帧算法或实际运动帧率。导出命名按实测时长或用版本号。若第一次因时间轴填错而技术失败，尚未登记观看或人工结论时，可更正 --edit 后重绑同一文件。

## 恢复和复用

需要比较版本时用 `compare-video old.mp4 new.mp4`。identical_files 比较文件全部字节，same_primary_decode 比较主视频的完整 RGB24 解码、帧时间戳、主音轨解码和采样时间。忽略附加轨道、字幕和容器元数据。只在对应范围内报告一致性。这项检查不产生任何观看或试听记录。

上下文恢复先执行 `report film.json --brief`，按 project.current 找当前主计划。用 `project film.json` 查计划关系及当前主计划的成片版本历史。完整 `report film.json` 核对 run、incomplete、feedback、previous、timeline、final、reused 和 next。未完成用原计划 --resume。未满足验收条件时报告缺项，不要反复渲染来填补观看能力的缺失。

同一实例、同一修订链直接父版本中，接线、参数、种子、已解析输入内容和输出摘要一致的步骤可以复用。模型文件原地替换或执行环境改变时用 `plan film-v2.json --submit --no-reuse`。复用结果不继承通过结论。程序只管理技能内登记的计划与文件，无法发现技能外未登记的修改，也不能自动从对话提取用户反馈。
