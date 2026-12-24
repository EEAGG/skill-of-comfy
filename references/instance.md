# H3-Dual 运行与故障处理

plan 和 run 支持 --native-only，需要在线节点定义。当前源码识别 Desktop 已配置的单项 tela-comfyui 例外，在该实例上自动限制为本地原生节点。脚本自行启动时保持禁用自定义节点。不要改变用户现有的 Desktop 配置。

所有 DSH 工作区使用同一入口和同一个 8188 服务。status 只检查。执行时 plan/run --submit 自动 ensure，已有合规服务会复用。需要单独准备实例时运行 ensure。不要直接执行 main.py，禁止自动换端口、切解释器、杀进程或禁用动态显存。

脚本读取 Desktop 的 installations.json 和 instance-model-paths 映射，核对 H3-Dual 的 .venv、端口进程树、GPU 参数、离线与自定义节点开关、共享 input/output。由脚本启动时仅监听 127.0.0.1。Desktop 已有的正常实例可按原配置监听。脚本拉起的服务独立于 Desktop 窗口，Desktop 未必显示为自己管理的会话。启动锁位于用户 .dsh/state/comfyui-desktop。多个 DSH 进程同时请求时会串行检查。脚本不控制其他程序在外部强制启动新进程。

| 信号 | 首选动作 |
|---|---|
| 8188 被占用、其他端口已有实例、身份不符 | 拒绝新启动和提交，报告 PID 和冲突。保留其他任务。 |
| 模型类别全部为空 | 优先修正实例映射。不要等待扫描或重新下载模型。 |
| 单个字段 unavailable | 看该模板 show 与报错字段，仅核对对应加载器。禁止静默换成另一模型。 |
| Invalid image/video file | 对照当前步骤输入名和共享 input。用 stage 暂存真实文件。 |
| ModelVBAR 的 pageout_callback 错误 | 复核实例 .venv。不要使用 standalone-env 解释器直接运行服务。 |
| 连接突然断开 | 先查 status 和本次 state.json，记录 prompt ID。进程崩溃与模型缺失分开诊断。先确认历史记录和本次输出，防止重复生成。 |
| HTTP 400 | 看脚本提取的节点与字段。完整响应在 .dsh/state/comfyui-desktop 下对应 ID 的 error.json 中。 |

已生成的视频用 `probe 路径` 查看元数据。图片用 read_image。服务日志和队列检查不需要浏览器。
