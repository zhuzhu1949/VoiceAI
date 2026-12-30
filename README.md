# VoiceAI · 本地语音悬浮助手

本地使用电脑和各类 AI（WorkBuddy、Codex、本地大模型）时，用户需反复切换窗口、复制粘贴指令与结果，Agent 执行过程缺少直观反馈，难以判断它是否在工作、进展到哪一步；同时希望有一个低开销、只在说话时出现的拟人化形象，让语音交互更自然，并辅助用语音操控 PC、调度不同 AI。

## 目录结构

```
悬浮助手/
├── lite.py              轻量版桌面胶囊（tkinter，推荐入口）
├── backend.py           本地后端服务：录音、识别、转述、投递、播报调度
├── dispatch.py          接收方选择与投递
├── recipient.py         收件人识别
├── intent_gate.py       口语意图门控（取消/确认/退下等）
├── dialog.py            本地短对话
├── dictation.py         听写与文本整理
├── recognize.py         本地 Whisper 语音识别
├── wakeword.py          语音唤醒
├── barge.py             播报打断
├── gesture.py           形象动作调度（由音量包络与交互阶段驱动）
├── nanami_view.py       形象窗口渲染（透明帧 + CPU 混合 DLL）
├── conversations.py     Codex 会话标题匹配与跳转
├── voice_plan.py        本地指令解析（打开应用/网页、切换模型、交办任务）
├── local_actions.py     本机操作白名单（浏览器打开网址、模型菜单匹配）
├── task_memory.py       任务主题记忆（按需读会话特征匹配历史任务）
├── 语音交互指南.md      口语指令与处理对照表
├── announce.py          进度播报
├── progress.py          进度跟踪
├── selfcheck.py         静默自检（--asr 使用示例录音）
├── config.json          默认配置
├── terms.txt            专名热词
├── electron/            旧版玻璃胶囊（Electron，源码与启动脚本）
├── portrait/            形象工程脚本与规划文档（不含模型与素材）
├── Delivery.cs 等       Windows 窗口适配 / 唤醒辅助源码
├── mix.c / mix_full.c   动作与嘴型混合 DLL 源码
└── test_*.py            单元测试与流程测试
docs/                    周报、实测记录、协议草案与形象设计说明
```

## 快速开始

1. 依赖：Windows、Python 3、本地 Whisper 模型（默认 small int8）、配套的 VoiceBridge 离线语音服务（负责朗读与 `status.json` 状态输出）。
2. 运行轻量版：`pythonw -X utf8 lite.py`（或双击桌面快捷方式）。
3. 静默自检：`python -B -X utf8 selfcheck.py --asr`。
4. 旧版玻璃胶囊：`electron/start.cmd`（需先 `npm install` 安装 electron）。
5. 形象窗口：`portrait/studio.py` 需在 Blender 5.3 后台运行重建；运行时只需要生成好的透明帧和 `nanami_mix.dll`（由 `mix.c` 编译）。

详细功能、语音指令、投递规则见 [悬浮助手/README.md](悬浮助手/README.md)、[悬浮助手/语音交互指南.md](悬浮助手/语音交互指南.md) 与 [悬浮助手/语音代发说明.md](悬浮助手/语音代发说明.md)。

## 近期更新（2026-12-30）

- **本机操作**：新增 `voice_plan.py` 与 `local_actions.py`，支持「打开计算器 / 用 Chrome 打开 GitHub / 在 Codex 里选择某个模型 / 打开 Codex 然后去某个聊天」等说法；只匹配完整命令，网页仅接受公开域名的简单路径，不执行口述脚本或带账号、查询参数的链接。
- **任务主题记忆**：`task_memory.py` 按需读取已索引会话末尾近期用户消息，提取短语特征匹配「让他继续优化虚拟形象动作」这类指代；只在内存中保留特征，不落库。
- **本地问答**：`voice_plan.local_answer` 覆盖简单算术、日期星期、聊天内记忆（如「我喜欢什么」），其余明确交办或提示可问 Codex。
- **自动路由**：右键菜单改为「自动判断 · 本机操作 / 对话 / 转达」，不再手动选择接收方；Codex 窗口按包族名识别，支持从开始菜单唤起。
- **动作**：`gesture.py` 增加随机点头与重音点头，眨眼频率略调高，语速驱动更跟手。
- 新增测试：`test_actions.py`、`test_autopilot.py`、`test_context.py`、`test_local_dialog.py`（全部使用 mock，不发送真实消息）。

## 文档与进度

- 每周进度：[docs/周报/2026-12-22.md](docs/周报/2026-12-22.md)、[docs/周报/2026-12-29.md](docs/周报/2026-12-29.md)
- 实测记录（延迟、内存、CPU、渲染耗时、已知问题）：[docs/实测记录.md](docs/实测记录.md)
- 进度播报协议草案（status.json 字段 + 多 Agent 上报格式）：[docs/进度播报协议.md](docs/进度播报协议.md)
- 桌宠形象设计说明（帧规范、动作表、3D 建模规划）：[docs/3D形象设计.md](docs/3D形象设计.md)
- 全身交互规划：[悬浮助手/portrait/全身交互规划.md](悬浮助手/portrait/全身交互规划.md)

## 实测摘要（2026-12-29）

| 项目 | 数值 |
| --- | --- |
| 播放开始 → 桌宠可见 | 0.12 s |
| 播放结束 → 桌宠隐藏 | 0.19 s |
| 口型包络粒度 | 80 ms/样本 |
| 单帧混合渲染（中位） | soft 0.174 ms / real 0.206 ms |
| `lite.py` 空闲内存 | 约 40.5 MB |
| `lite.py` 播放期间 CPU | 15.1%（单核） |
| 单元测试 | 11 项直接通过 + `test_motion.py` 通过 |

完整数据、测量方法与已知问题见 [docs/实测记录.md](docs/实测记录.md)。演示录屏与形象素材因涉及真人形象未随仓库分发，可按 `docs/3D形象设计.md` 自备素材在本地重建。

## 隐私说明

本仓库只包含助手源码、配置模板与文档，**不包含**：

- 真人参考照片、三视图与任何形象素材（`avatar/ref/`、`portrait/references/`、`portrait/reference.png`、`Nanami.blend` 等）；
- 本地 Whisper 模型权重、Python 虚拟环境、Electron `node_modules`；
- 录音、语音样本、日志、截图、备份目录；
- 任何 API 密钥或账号凭据。

代码层面的脱敏处理：

- `conversations.py` 中的 Codex 会话 ID 已改为环境变量 `VOICEAI_MAIN_THREAD` / `VOICEAI_SECOND_THREAD`，缺省为占位值，请替换为你自己的会话 ID；
- `config.json` 中的麦克风设备名已清空，按本机设备填写；
- `electron/make_shortcut.py` 的桌面路径改为读取系统用户目录。

语音识别与问答均在本机完成，不上传录音。运行时请勿在公开场合泄露敏感文本。
