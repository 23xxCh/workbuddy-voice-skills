---
name: unisound-audio
description: 调用云知声 Unisound MaaS 平台音频全系列能力的统一工具。涵盖同步语音合成 TTS（WebSocket）、一句话语音识别 ASR、异步长音频转写（带说话人分离）、声音克隆、音色设计、系统音色表。当用户要语音合成、文字转语音、语音识别、音频转文字、声音克隆/复刻、音色克隆、文字描述生成音色、长音频转写、会议转写、方言识别（粤语/四川话等）、热词识别时使用。支持 24 种语言 + 12 种方言，音色支持情绪/语速/音量控制。API Key 走 config.json，纯标准库零依赖。
agent_created: true
---

# 云知声 Unisound 音频 Skill

一个脚本 `scripts/unisound_audio.py` 封装云知声 MaaS 平台 **6 个音频能力**，纯标准库零依赖（含手写 WebSocket 客户端，无需 websockets 库）。全部能力已用真实 API 实测通过。

## 何时使用

- 文字转语音、语音合成、配音、有声书 → `tts`
- 语音转文字、识别音频内容、方言识别、热词识别 → `asr`
- 长音频转写、会议记录、说话人分离 → `asr-long`
- 复刻某个人的声音、声音克隆、品牌音色 → `clone`
- 用文字描述造一个音色、音色设计 → `design`
- 查有哪些音色 → `voices`

## 鉴权配置

Key 优先级：`--api-key` 参数 > `scripts/config.json` > 环境变量 `UNISOUND_API_KEY`（config.json 显式预置优先，避免环境变量污染）。

在 `scripts/config.json` 填入：
```json
{"api_key": "你的 API Key"}
```

## 能力一览

| 能力 | 命令 | 协议 | 说明 |
|---|---|---|---|
| 同步语音合成 | `tts` | WebSocket | u2-tts，<500 字，11 音色，流式音频 |
| 一句话识别 | `asr` | WebSocket | u2-asr，中文/英文 60s，支持方言/热词 |
| 异步长音频转写 | `asr-long` | HTTP | 最长 5 小时，说话人分离、时间戳 |
| 声音克隆 | `clone` | HTTP | 上传样本 wav → 生成可复用 voice_id |
| 音色设计 | `design` | HTTP | 文字描述 → 生成音色 + 试听 |
| 系统音色表 | `voices` | 内置 | 11 个音色，支持 `--search` 搜索 |

## 用法示例

语音合成（默认 mp3）：
```bash
python scripts/unisound_audio.py tts --text "你好，欢迎使用云知声语音" --voice cn_male_chenyu --output out.mp3
```

带情绪/方言（仅 cn_male_chenyu 支持）：
```bash
python scripts/unisound_audio.py tts --text "今天真开心" --emotion happy --dialect sichuan --output out.mp3
```

一句话识别（支持 wav/pcm，自动转 16k mono）：
```bash
python scripts/unisound_audio.py asr --audio clip.wav --lang zh-CN --hotwords 云知声 元宇宙
```

长音频转写（带说话人分离）：
```bash
python scripts/unisound_audio.py asr-long --audio meeting.mp3 --lang zh-CN --output result.txt
```

声音克隆（样本需单声道 wav，5 秒~2 分钟，推荐 5-15 秒）：
```bash
python scripts/unisound_audio.py clone --sample voice.wav --voice-id my-voice --preview-text "你好，这是克隆音色"
```

音色设计：
```bash
python scripts/unisound_audio.py design --prompt "温柔低沉的中年男声，像深夜电台主持人" --preview-text "夜深了，欢迎收听午夜电台"
```

查音色：
```bash
python scripts/unisound_audio.py voices
python scripts/unisound_audio.py voices --search 晨宇
```

## 关键参数

- **音色 voice_id**：`cn_male_chenyu`（晨宇，唯一支持情绪）、`cn_female_shasha`（莎莎，多语种）、`cn_female_jiajia`、`en_male_johnny`、`en_female_jane` 等 11 个，`voices` 查看完整表
- **情绪 emotion**：happy/angry/depressed/whisper/loudly/neutral（仅 cn_male_chenyu + 中文 + default 方言）
- **方言 dialect**：default / yueyu（粤语）/ sichuan（四川话，仅 cn_male_chenyu）
- **格式 format**：mp3（默认）/ pcm；采样率 sr：8000/16000/24000/32000
- **语言**：tts `--language zh/ja/ko/th/vi/id/ms/my/lo/km/tl/en`；asr `--lang zh-CN` 等

## 踩坑记录（实测）

1. **TTS/ASR 走 WebSocket，不是 HTTP**：`wss://maas-api.unisound.com/v1/ws/tts` 和 `/v2/ws/asr/oneshot`，鉴权在握手 header `Authorization: Bearer`。本脚本用纯标准库手写 WebSocket 客户端，无需装 websockets。
2. **TTS 返回的 pcm 前 8 字节是 `unis` UTF-16LE 标记头**（`u\x00n\x00i\x00s\x00`），直接存 pcm 播放开头会有杂音；脚本 `asr` 命令读取 pcm 时自动剥离，`tts` 默认输出 mp3 无此问题。
3. **ASR 只吃 16k/16bit/mono 裸 pcm**：脚本 `asr` 读取 wav 时自动转 mono + 重采样；mp3 需先用 ffmpeg 转 wav（纯标准库无法解码 mp3）。
4. **布尔参数传字符串**：WebSocket start 帧里 `variable`/`punctuation`/`server_vad` 要传 `"true"`/`"false"` 字符串，不是布尔。
5. **声音克隆两步走**：先 `POST /v1/files/upload`（purpose=voice_clone）拿 `file_id`，再 `POST /v1/audio/voices/clone`。样本必须单声道 wav、5 秒~2 分钟，太短会被拒。
6. **异步转写路径**：创建 `POST /v1/audio/asr/tasks`（body 平铺 file_id/model/format），查询 `GET /v1/audio/asr/tasks/{task_id}`，成功状态是 `Success`（大小写敏感）。
7. **音色绑定能力**：情绪/方言只有 cn_male_chenyu 支持；部分音色在多语种下不支持 speed/volume/pitch/bright 调整，详见 references/api.md。
8. **鉴权优先级**：config.json 显式预置 > 环境变量，避免环境里残留的 `UNISOUND_API_KEY` 污染。

## 文件结构

```
unisound-audio/
├── SKILL.md                    ← 本文件
├── scripts/
│   ├── unisound_audio.py       ← 统一 CLI（6 命令，纯标准库）
│   └── config.json             ← API Key（本地真实，仓库脱敏）
└── references/
    └── api.md                  ← 各接口详细参数、音色表、错误码
```

## 能力边界

- TTS 单次文本 <500 字；更长文本走异步长文本合成（本 skill 未封装）
- 一句话 ASR 单次上限：中文/英文约 60 秒，其他语言约 25 秒；更长用 `asr-long`
- 实时对话（全双工 WebSocket 流式）本 skill 未封装，仅覆盖一次性/异步场景
