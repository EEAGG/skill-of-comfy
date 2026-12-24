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

每条用户反馈单独登记，使用稳定的英文、数字、下划线或短横线 ID。重复反馈复用原 ID。新要求用新 ID。默认按最终视频编号，指定 --step p1 时按该段的局部帧号。无法确定位置时省略 --at。登记立即撤销当前交付资格，下一版继续核查。相同 ID 在多个版本反复出现时，revise 需要 --strategy 写明实质调整和验证方法。修订计划创建后又收到父版本反馈时，重新从父版本创建新草稿。保持用户要求，修改与假设对应的变量。

只需要修改后期时，保留渲染结果，在原计划上对新的成片重新 finalize。不能用重绑同一文件跳过反馈。若改变剪辑长度，用 `finalize film.json recut.mp4 --edit edit.json`。edit.json 仅放上例 delivery 内的对象，直接以 clips 为键，无需改动原计划或重复渲染。清单的显式切点需在新片范围内。若指定成片尺寸，在 delivery 内加入 `"size":[1920,1080]`。保留原先的最低时长、音轨和画布条件，按动作和剪辑重新定位复查帧。

## 恢复和复用

需要比较版本时用 `compare-video old.mp4 new.mp4`。identical_files 比较文件全部字节，same_primary_decode 比较主视频的完整 RGB24 解码、帧时间戳、主音轨解码和采样时间。忽略附加轨道、字幕和容器元数据。只在对应范围内报告一致性。这项检查不产生任何观看或试听记录。

上下文恢复、接到补充要求或交付前先执行 `report film.json`。核对 run、incomplete、feedback、previous、timeline、final、reused 和 next。未完成用原计划 --resume。未满足验收条件时报告缺项，不要反复渲染来填补观看能力的缺失。

同一实例、同一修订链直接父版本中，接线、参数、种子、已解析输入内容和输出摘要一致的步骤可以复用。模型文件原地替换或执行环境改变时用 `plan film-v2.json --submit --no-reuse`。复用结果不继承通过结论。程序只管理技能内登记的计划与文件，无法发现技能外未登记的修改，也不能自动从对话提取用户反馈。
