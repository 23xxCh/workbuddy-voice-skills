---
name: rime-audio
description: 调用 Rime 语音能力的统一工具。涵盖语音合成 TTS（Coda 旗舰 313 音色 10 语种 / Mist v3 低延迟，MP3/WAV/Opus/PCM 多格式）、语音识别 ASR（WebSocket 流式，13 语种含中文普通话，written/verbatim/tagged 模式，自动语言检测，热词）、音色列表（公开免费，313+ 音色元数据）、词汇覆盖检查 OOV、文本规范化 textnorm。当用户要语音合成、配音、语音转文字、会议转写、查 Rime 音色、预览数字日期读法时使用。纯标准库零依赖，API Key 走 config.json。
agent_created: true
---

# Rime 语音 Skill

一个脚本 `scripts/rime_audio.py` 封装 Rime 语音 **5 个能力**，纯标准库零依赖（含手写 WebSocket 客户端）。

## ✅ 当前 Key 实测状态（2026-12）

全部 5 个能力已用真实 key 实测通过：
- `tts` Coda/Mist v3 双模型、MP3/WAV/Opus 格式、语速倍率 ✅（实测输出正常音频）
- `asr` 英文自动检测、英文指定语种、中文普通话（cmn）、verbatim 模式、热词 ✅（识别准确，中文实测「起床啦，太阳都晒到屁股了…」完全正确）
- `voices` 清单视图（313 Coda + 78 Mist v3）+ 详情视图（654 条元数据）✅
- `oov` 词汇覆盖检查 ✅
- `textnorm` 文本规范化 ✅

## 何时使用

- 文字转语音、配音、多语种朗读 → `tts`
- 语音转文字、会议纪要、字幕、中文转写 → `asr`
- 查 Rime 音色/选型 → `voices`
- 检查生僻词/品牌名能否正确发音 → `oov`
- 预览数字/日期/电话号的读法 → `textnorm`

## 鉴权配置

优先级：`--api-key` 参数 > `scripts/config.json` > 环境变量 `RIME_API_KEY`。

`scripts/config.json`：
```json
{"api_key": "你的 API Key"}
```

Key 在 [Rime dashboard](https://app.rime.ai/tokens) 创建，同一个 key 覆盖 TTS 和 STT。`voices` 是公开端点，无需 key。

## 能力一览

| 能力 | 命令 | 计费 | 说明 |
|---|---|---|---|
| 语音合成 | `tts` | 按字符 | Coda/Mist v3 双模型，MP3/WAV/Opus/OGG/PCM/PCMU，≤1000 字符 |
| 语音识别 | `asr` | 按时长 | WebSocket 流式，13 语种含中文，written/verbatim/tagged，热词 |
| 音色列表 | `voices` | 免费 | 清单/详情两视图，可按模型/语种/关键词筛选 |
| 词汇覆盖 | `oov` | 免费 | 返回词典外单词（best-effort 发音） |
| 文本规范化 | `textnorm` | 免费 | 预览数字/日期/电话读法 |

## 用法示例

语音合成（Coda 旗舰，默认）：
```bash
python scripts/rime_audio.py tts --text "你好，欢迎使用 Rime。" --voice astra --model coda --output out.mp3
```

语音合成（Mist v3 低延迟 + WAV）：
```bash
python scripts/rime_audio.py tts --text "Hello from Rime." --voice luna --model mistv3 --format wav --output out.wav
```

语音识别（中文普通话）：
```bash
python scripts/rime_audio.py asr --audio meeting.mp3 --language cmn --output result.txt
```

语音识别（英文自动检测 + 逐字模式 + 热词）：
```bash
python scripts/rime_audio.py asr --audio call.mp3 --mode verbatim --hotwords "Northwind Air,FlexPlus"
```

查音色（清单/详情）：
```bash
python scripts/rime_audio.py voices --model coda
python scripts/rime_audio.py voices --detail --search astra
python scripts/rime_audio.py voices --detail --lang spa --limit 30
```

词汇覆盖 / 文本规范化：
```bash
python scripts/rime_audio.py oov --text "hello kubectl blorbify"
python scripts/rime_audio.py textnorm --text "Call me at 555-1234 on June 5th, 2026."
```

## 关键参数

- **模型 model**：`coda`（旗舰，313 音色，10 语种，质量最高）/ `mistv3`（低延迟 ~37ms P50，78 音色，英/法/德/西）。模型由 host 决定：coda→coda.api.rime.ai，mistv3→mist.api.rime.ai
- **音色 voice**：`astra`/`luna`/`celeste`（女声）、`orion`/`masonry`（男声）等；每个音色只服务一种语言；用 `voices --detail` 查全部元数据（性别/年龄/风格/描述）
- **语种 lang（TTS）**：en/es/fr/pt/de/ja/ar/hi/it/nl（BCP47 tag）；`coda` 覆盖 10 种，`mistv3` 仅 en/fr/de/es
- **格式 format**：mp3（通用）/ wav（无损 RIFF）/ opus（最小，WebM 容器）/ ogg / pcm（裸 L16，无头）/ pcmu
- **语速 speed**：>1 变快，<1 变慢（脚本内部取倒数映射到 timeScaleFactor，因为 Rime 的 timeScaleFactor >1 是变慢）
- **ASR 语种 language**：`auto`（自动检测）/ `cmn`（普通话）/ en/es/fr/de/ja/ko 等 13 种；中文用 `cmn` 而非 `zh`
- **ASR 模式 mode**：written（书面，默认）/ verbatim（逐字保留 filler）/ tagged（带声音标签，仅 de/en/es/fr/it/nl）
- **ASR 热词 hotwords**：逗号分隔，提高专有名词识别率

## 踩坑记录（实测）

1. **模型由 host 决定，body 无 modelId**：Coda 走 `https://coda.api.rime.ai/`，Mist v3 走 `https://mist.api.rime.ai/`；省略 modelId 默认走 Mist v3，Coda 从不默认。
2. **必须带 Accept 头**：TTS 响应格式由 `Accept` 决定（`audio/mpeg`=mp3、`audio/wav`=wav 等）；无 Accept 返回 400，`*/*` 返回 WAV。脚本已按 format 自动设置。
3. **`audio/pcm`（audio/L16）无 WAV 头**：直接是裸 16-bit PCM，播放器打不开；要能播放选 wav。
4. **TTS 音频是字节流，不是 base64/hex**：直接 `response.content` 写文件即可。
5. **timeScaleFactor 语义反直觉**：Rime 的 `timeScaleFactor` >1 变慢、<1 变快（与语速直觉相反）；脚本 `--speed` 用直觉语义（>1 变快）并取倒数映射。
6. **STT 音频必须 16kHz 单声道 PCM16**：脚本自动用 ffmpeg 把任意音频转成 `pcm_s16le` 16k mono；也支持直接传 `.pcm`。单条消息 ≤64KiB（脚本按 3200 字节=100ms 分块），总量 ≤16MiB。
7. **STT 走 WebSocket 且 key 只在 header**：URL `wss://stt.api.rime.ai/ws` 不接受任何 query 参数；key 放在 upgrade 的 `Authorization: Bearer` 头。浏览器原生 WebSocket 无法设 header，需后端代理。脚本用纯标准库手写握手+帧编解码（复用云知声实测实现）。
8. **STT 会话流程**：先发 `start`（含 outputContract=REVISED_HYPOTHESES，5 秒内）→ 多次 `audio`（base64）→ `end` → 收 `done` 取最终文本。发完 `end` 必须继续读直到 `done`/`error`/`cancelled`。
9. **STT 中文 tag 是 `cmn` 不是 `zh`**：`zh`/`zh-TW` 会被解析为 `cmn`（普通话）；不支持粤语 `yue`。
10. **STT 模式差异**：written 把 10 以上数字写成阿拉伯数字、逐字 verbatim 写成口语单词（实测 "v3"→"V. three"）；tag 模式带 `[laugh]` 等声音标签。
11. **voices 双端点**：`all-v2.json` 按 model→lang 组织音色名（清单）；`voice_details.json` 是 654 条平铺元数据（gender/age/dialect/styles/description/modelId/lang）。两者公开无需 key。
12. **TTS 不支持中文音色**：Coda 的 10 语种里没有中文（cmn）；如需中文语音合成本 skill 无对应音色，但 ASR 支持中文识别。

## 文件结构

```
rime-audio/
├── SKILL.md
├── scripts/
│   ├── rime_audio.py        ← 统一 CLI（5 命令，纯标准库+手写 WebSocket）
│   ├── config.json          ← API Key（本地真实，仓库脱敏）
│   └── config.example.json  ← 仓库脱敏模板
└── references/
    └── api.md               ← 接口详细参数、音色表、错误码
```

## 能力边界

- TTS 单次文本 ≤1000 字符；流式 WebSocket TTS（更低延迟）本 skill 未封装（用 HTTP 流式响应）
- Coda 自定义词典 customLexicon、Mist v3 内联发音 phonemizeBetweenBrackets 本 skill 未封装
- STT gRPC 单一请求整段 WAV（≤16MiB/524s）本 skill 未封装（用 WebSocket）
- Prism 语音对话（speech-to-speech）本 skill 未封装
