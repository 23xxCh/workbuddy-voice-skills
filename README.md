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
