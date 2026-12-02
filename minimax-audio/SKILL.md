---
name: minimax-audio
description: 调用 MiniMax 海螺语音能力的统一工具。涵盖同步语音合成 TTS（speech-2.8 系列，100+ 音色/情绪标签/语气词）、语音识别 ASR（说话人分离/时间戳/SRT-VTT 字幕/流式）、声音克隆、音色设计、音色列表、文件上传。当用户要语音合成、配音、有声书、语音转文字、会议转写、字幕生成、复刻声音、造音色、查 MiniMax 音色时使用。纯标准库零依赖，API Key 走 config.json。
agent_created: true
---

# MiniMax 海螺语音 Skill

一个脚本 `scripts/minimax_audio.py` 封装 MiniMax 海螺语音 **6 个能力**，纯标准库零依赖。

## ✅ 当前 Key 实测状态（重要）

当前预置 Key 已用真实请求实测（2026-12）：
- `tts` 语音合成 ✅ 可用（speech-2.8-hd，实测输出 96KB/5.9s 音频）
- `asr` 语音识别 ✅ 可用（verbose_json 说话人分离，中文识别准确）
- `voices` 音色列表 ✅ 可用（327 个系统音色）
- `upload` 文件上传 ✅ 可用（返回 file_id）
- `clone` 声音克隆 ⚠️ 上传样本成功，但建模接口报 `2061`：`your current token plan not support model, voice_clone`
- `design` 音色设计 ⚠️ 报 `2061`：`your current token plan not support model, preview_text`

**说明**：`2061` 是当前 Key 的 token plan 套餐权限限制，非脚本或参数问题（换 speech-2.8-hd/02-hd/2.6-hd、合法 voice_id 均复现）。这是**按量计费（token plan）Key 与按次计费 Key 的能力差异**——克隆/设计通常需要开通对应能力或使用按次计费套餐。脚本已内置 2061 友好提示。接口路径、参数、鉴权均已验证正确，换有对应权限的 Key（改 `scripts/config.json` 或用 `--api-key`）即可用全部能力。

## 何时使用

- 文字转语音、配音、有声书、多语种朗读 → `tts`
- 语音转文字、会议纪要、说话人分离、字幕导出 → `asr`
- 复刻某个人的声音 → `clone`
- 文字描述生成音色 → `design`
- 查音色 → `voices`，上传文件 → `upload`

## 鉴权配置

优先级：`--api-key` 参数 > `scripts/config.json` > 环境变量 `MINIMAX_API_KEY`。

`scripts/config.json`：
```json
{"api_key": "你的 API Key"}
```

Base URL 固定国内版 `api.minimax.cn/v1`（国际版 `api.minimax.io` 需另一套 key，国内 key 不通）。

## 能力一览

| 能力 | 命令 | 计费 | 说明 |
|---|---|---|---|
| 同步语音合成 | `tts` | 按字符 | speech-2.8/2.6/02/01 系列，100+ 音色，音频 hex 编码 |
| 语音识别 | `asr` | 按时长 | asr-1.0，说话人分离、SRT/VTT 字幕、流式 |
| 声音克隆 | `clone` | 按次 | 上传样本 + 克隆两步，可指定风格音频 |
| 音色设计 | `design` | 按次 | 文字描述生成音色 + hex 试听音频 |
| 音色列表 | `voices` | 免费 | 系统/克隆/设计音色，支持搜索 |
| 文件上传 | `upload` | 免费 | 克隆前置，目的 voice_clone/prompt_audio 等 |

## 用法示例

语音合成：
```bash
python scripts/minimax_audio.py tts --text "今天是不是很开心呀" --voice male-qn-qingse --emotion happy --output out.mp3
```

语音识别（含说话人分离）：
```bash
python scripts/minimax_audio.py asr --audio meeting.mp3 --response-format verbose_json --output result.json
```

导出字幕：
```bash
python scripts/minimax_audio.py asr --audio video.mp3 --response-format srt --output subtitle.srt
```

声音克隆：
```bash
python scripts/minimax_audio.py clone --sample voice.mp3 --voice-id my-voice --preview-text "你好，这是克隆音色"
```

音色设计：
```bash
python scripts/minimax_audio.py design --prompt "悬疑故事播音员，声音低沉富有磁性" --preview_text "夜深了..." --output trial.wav
```

查音色 / 上传：
```bash
python scripts/minimax_audio.py voices
python scripts/minimax_audio.py voices --search 青年
python scripts/minimax_audio.py upload --file sample.mp3 --purpose voice_clone
```

## 关键参数

- **模型 model**：`speech-2.8-hd`（最新高清，支持语气词标签）/ `speech-2.8-turbo`（快速）/ `speech-2.6-hd` / `speech-02-hd` 等 8 个
- **音色 voice_id**：`male-qn-qingse`（青涩青年）、`female-shaonv`（少女）、`female-yujie`（御姐）、`audiobook_male_1`（有声书）等，`voices` 拉完整列表
- **语速/音量/音高**：speed 0.5-2（默认 1）、vol 0-2（默认 1）、pitch -12~12（默认 0）
- **语气词标签**：仅 speech-2.8 系列，文本中插 `(laughs)` `(sighs)` `(coughs)` 等 20+ 种
- **ASR 格式**：json（纯文本）/ verbose_json（说话人+时间戳）/ srt / vtt；流式仅支持 json
- **language**：ASR 用 `zh`/`yue`/`en`/`ja`/`ko` 等，不传则自动混合识别

## 踩坑记录（实测）

1. **音频是 hex 编码，不是 base64**：TTS 的 `data.audio` 和音色设计的 `trial_audio` 都是十六进制字符串，脚本用 `bytes.fromhex()` 解码。
2. **余额不足有两种表现**：TTS/设计/克隆走 `base_resp.status_code=1008`（HTTP 200），ASR 走 HTTP 402 + OpenAI 风格错误体 `insufficient_balance_error`。脚本两种都识别并给友好提示。
2b. **套餐权限 2061**：token plan（按量计费）Key 不支持 `clone` 建模和 `design` 音色设计，报 `2061 your current token plan not support model, <能力>`；与余额无关，需换按次计费 Key 或开通对应能力。脚本已识别并给友好提示。
3. **国内版 vs 国际版**：`api.minimax.cn`（国内）和 `api.minimax.io`（国际）是两套账号体系，国内 key 打国际版报 `2049 invalid api key`。本 skill 固定国内版。
4. **get_voice 要传 `{"voice_type":"all"}`**：空 `{}` 会报 `2013 invalid params`。
5. **ASR 单次音频 ≤500 秒 / ≤50MB**：超长会 400/413，不支持裸 PCM；建议单声道 16k 或 mp3/aac/opus。
6. **声音克隆两步**：先 `POST /v1/files/upload`（purpose=voice_clone）拿 file_id，再 `POST /v1/voice_clone`。样本要求 mp3/m4a/wav、10 秒~5 分钟、<20MB；风格音频 <8 秒。
7. **verbose_json/srt/vtt 不能与 stream=true 同用**，流式只支持 json。
8. **鉴权优先级**：config.json 显式预置 > 环境变量，避免环境残留 key 污染。

## 文件结构

```
minimax-audio/
├── SKILL.md
├── scripts/
│   ├── minimax_audio.py     ← 统一 CLI（6 命令，纯标准库）
│   └── config.json          ← API Key（本地真实，仓库脱敏）
└── references/
    └── api.md               ← 接口详细参数、音色表、错误码
```

## 能力边界

- t2a_v2 单次文本 <10000 字符，>3000 字符建议流式（本 skill 用非流式）
- 异步长文本合成（t2a_async_v2，10 万字符）本 skill 未封装
- 实时 WebSocket 语音合成本 skill 未封装
