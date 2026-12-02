# WorkBuddy Skills

集中存放 WorkBuddy 自定义 Skill 的仓库。每个 skill 一个独立目录，遵循 skill-creator 规范结构。

## Skills 清单

| Skill | 说明 | 状态 |
|---|---|---|
| [doubao-voice](doubao-voice/) | 火山引擎「豆包语音」全系列能力统一客户端（TTS 3.0 / 音色库 / ASR / 翻译 / 播客 / 复刻 / 设计 / 查询 / 同传 / 实时语音） | ✅ 10 项中 9 项实测可用 |
| [mimo-audio](mimo-audio/) | 小米 MiMo 音频能力统一客户端（TTS 2.5 预置音色 / ASR 语音识别 / 音色克隆 / 音色设计） | ✅ 4 项全部实测可用 |
| [moss-audio](moss-audio/) | 模思 MOSS 音频能力统一客户端（单人 TTS / 音色库 / 音色克隆 / 音色设计 / 转写 ASR / 多人对话 TTSD） | ✅ 6 项全部实测可用 |
| [bailian-audio](bailian-audio/) | 阿里云百炼语音能力统一客户端（Qwen-Audio-TTS / ASR / Qwen-Omni 语音对话 S2S / 音色复刻 / 音色设计 / 音色列表） | ✅ 6 项全部实测可用 |
| [elevenlabs-audio](elevenlabs-audio/) | ElevenLabs 语音能力统一客户端（STT scribe_v3 / TTS / 音色克隆 / 音色列表 / 模型列表） | ✅ STT/TTS 实测可用，voices/models 缺读权限 |
| [stepfun-audio](stepfun-audio/) | 阶跃星辰 StepFun 语音能力统一客户端（TTS 情绪风格标签 / ASR / 音色复刻 / 音色表） | ✅ TTS/ASR 实测可用 |
| [deepseek-audio](deepseek-audio/) | DeepSeek 语音能力统一客户端（TTS stella女/tide男 / ASR） | ✅ 2 项全部实测可用 |
| [unisound-audio](unisound-audio/) | 云知声 Unisound MaaS 语音能力统一客户端（同步 TTS / 一句话 ASR / 异步长音频转写带说话人分离 / 声音克隆 / 音色设计 / 系统音色表，纯标准库 WebSocket） | ✅ 6 项全部实测可用 |
| [minimax-audio](minimax-audio/) | MiniMax 海螺语音能力统一客户端（TTS speech-2.8 / ASR 说话人分离+字幕 / 声音克隆 / 音色设计 / 音色列表 / 文件上传） | ✅ TTS/ASR/voices/upload 实测可用；clone/design 返回 2061（token plan 套餐不含该能力，需换按次计费 Key） |
| [rime-audio](rime-audio/) | Rime 语音能力统一客户端（TTS Coda 旗舰 313 音色/Mist v3 低延迟 / ASR 13 语种含中文+热词 / 音色列表 / OOV 词汇检查 / 文本规范化） | ✅ 5 项全部实测可用 |
| [xunfei-speech](xunfei-speech/) | 科大讯飞语音能力统一客户端（在线语音合成 TTS 流式版 / 语音听写 ASR 流式版，HMAC-SHA256 鉴权 + 手写 WebSocket，纯标准库） | ✅ 2 项全部实测可用 |

## 语音 Skill 横评

状态均为真实凭证实测（2026-12），✅ 可用 / ⚠️ 受限 / ❌ 无。

| 厂商 | 语音合成 | 语音识别 | 声音克隆 | 音色设计 | 音色规模 | 实测 |
|---|---|---|---|---|---|---|
| 豆包（火山） | ✅ | ✅ | ✅ | ⚠️ 需预付费音色 | 540 | 10 项 9 项通 |
| 小米 MiMo | ✅ | ✅ | ✅ | ✅ | 8 预置 | 4 项全通 |
| 模思 MOSS | ✅ | ✅ | ✅ | ✅ | 账号音色库 | 6 项全通 |
| 阿里百炼 | ✅ | ✅ | ✅ | ✅ | 多系统音色 | 6 项全通 |
| ElevenLabs | ✅ | ✅ | ✅ | ❌ | 大量 | STT/TTS 通，列表缺权限 |
| 阶跃星辰 | ✅ | ✅ | ✅ | ❌ | 60+ | 4 项全通 |
| DeepSeek | ✅ | ✅ | ❌ | ❌ | 2 | 2 项全通 |
| 云知声 | ✅ | ✅ | ✅ | ✅ | 11 | 6 项全通 |
| MiniMax | ✅ | ✅ | ⚠️ 套餐限制 | ⚠️ 套餐限制 | 327 | 4 通 2 受限 |
| Rime | ✅ | ✅ | ❌ | ❌ | 313+78 | 5 项全通 |
| 科大讯飞 | ✅ | ✅ | ❌ | ❌ | 少量 | 2 项全通 |

按场景选型：

- **中文配音表现力**：豆包（540 音色 + 情绪指令）、MiniMax（speech-2.8 语气词标签）、阶跃星辰（情绪/方言标签）
- **英文/多语种最地道**：ElevenLabs（90+ 语种、词级时间戳字幕）、Rime（Coda 313 音色）—— 注意 Rime 的 TTS 没有中文音色，只做识别
- **要克隆自己的声音**：豆包、小米、MOSS、百炼、云知声五家完整可用；小米每次带样本、其余建一次可复用；MiniMax 被 token plan 套餐挡住
- **长音频/会议转写**：云知声（5 小时 + 说话人分离 + 12 方言）、MOSS（60 分钟）、ElevenLabs（词级字幕）、MiniMax（SRT/VTT）
- **语音对话（S2S）**：仅百炼（Qwen-Omni）
- **播客/同传/翻译**：豆包独有
- **低延迟**：Rime Mist v3（约 37ms）、ElevenLabs turbo（约 100ms）
- **极简够用**：DeepSeek（仅 stella/tide 两音色）、科大讯飞（中文识别一字不差，HMAC 签名鉴权、发音人需单独开通）

一句话总结：全面性豆包最强，克隆/设计最全的是小米、MOSS、百炼、云知声，多语种看 ElevenLabs 和 Rime，长音频转写看云知声，语音对话看百炼。

## 目录结构规范

```
skill-name/
├── SKILL.md              # 必需：frontmatter + 使用说明
├── scripts/              # 可执行脚本
├── references/           # 按需加载的参考文档
└── assets/               # 输出类素材（可选）
```

## 安全提示

- **API Key 绝不提交到仓库**。已通过 `.gitignore` 忽略所有 `config.json`。
- 使用前将 `scripts/config.example.json` 复制为 `scripts/config.json` 并填入自己的 Key，
  或通过 `--api-key` 参数传入。
- doubao-voice 环境变量：`DOUBAO_VOICE_API_KEY`；mimo-audio 环境变量：`MIMO_API_KEY`；moss-audio 环境变量：`MOSS_API_KEY`；bailian-audio 环境变量：`DASHSCOPE_API_KEY`；elevenlabs-audio 环境变量：`ELEVENLABS_API_KEY`；stepfun-audio 环境变量：`STEPFUN_API_KEY`；deepseek-audio 环境变量：`DEEPSEEK_API_KEY`；unisound-audio 环境变量：`UNISOUND_API_KEY`；minimax-audio 环境变量：`MINIMAX_API_KEY`；rime-audio 环境变量：`RIME_API_KEY`；xunfei-speech 环境变量：`XUNFEI_APP_ID` / `XUNFEI_API_KEY` / `XUNFEI_API_SECRET`（三件套，config.json 里是 app_id/api_key/api_secret）。

## 使用

将某个 skill 目录放到 `~/.workbuddy/skills/` 下即可在 WorkBuddy 中直接调用。
