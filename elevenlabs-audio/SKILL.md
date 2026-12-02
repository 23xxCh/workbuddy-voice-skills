---
name: elevenlabs-audio
description: ElevenLabs 语音能力统一客户端。当用户要语音合成（TTS）、语音识别（STT/转写/字幕）、音色克隆、查音色或模型列表，且涉及 ElevenLabs 时使用。零依赖 Python CLI，纯标准库，scribe_v3 识别 strongest。
agent_created: true
---

# elevenlabs-audio — ElevenLabs 语音能力

一个脚本 `scripts/elevenlabs_audio.py` 封装 ElevenLabs 5 个语音能力，纯标准库零依赖。

## 何时使用
- 「用 ElevenLabs 合成语音」「换个地道英文音色念这段」
- 「语音转文字」「带时间戳的字幕」（scribe_v3 词级时间戳很准）
- 「克隆这个声音」
- 「列出 ElevenLabs 音色/模型」

## 鉴权
`xi-api-key` header。`--api-key` > `scripts/config.json` > 环境变量 `ELEVENLABS_API_KEY`。config.json 已预置 key。

## 五个命令

### stt — 语音识别（强力推荐）
```
python scripts/elevenlabs_audio.py stt --audio audio.mp3
python scripts/elevenlabs_audio.py stt --audio audio.mp3 --verbose --srt out.srt
```
- 默认模型 `scribe_v3`（90+ 语种，词级时间戳，说话人分离）
- 输出识别文本；`--verbose` 打印语种和置信度；`--srt` 导出词级时间戳字幕
- 实测中文识别准确，返回 `language_code` / `language_probability` / `words[]`

### tts — 语音合成
```
python scripts/elevenlabs_audio.py tts --text "Hello world." --voice JBFqnCBsd6RMkjVDRZzb --output out.mp3
```
- `--model` 默认 `eleven_v4`（最富表现力，90+语种）；还有 `eleven_v4_turbo`（低延迟~100ms）、`eleven_multilingual_v2`、`eleven_flash_v2_5`（低价）
- `--voice` 传 voice_id；常用：Rachel `21m00Tcm4TlvDq8ikWAM`、Adam `pNInz6obpgDQGcFmaJgB`、George `JBFqnCBsd6RMkjVDRZzb`、Bella `EXAVITQu4vr4xnSDxMaL`
- `--output-format` 默认 `mp3_44100_128`
- `--style` 开启 stability/similarity 微调（`--stability` / `--similarity`）

### clone — 音色克隆
```
python scripts/elevenlabs_audio.py clone --sample sample.mp3 --name "我的音色"
```
- 多个样本用逗号分隔；返回 voice_id，之后 `tts --voice <voice_id>` 使用

### voices / models — 列表（辅助）
```
python scripts/elevenlabs_audio.py voices
python scripts/elevenlabs_audio.py models
```

## 实测记录（2026-12-02，真 key 跑通）
| 能力 | 结果 |
|---|---|
| stt | ✅ 中文识别准确，出词级时间戳 |
| tts | ✅ 出 mp3（21KB） |
| voices | ⚠️ 当前 key 缺 `voices_read` 权限（401） |
| models | ⚠️ 当前 key 缺 `models_read` 权限（401） |

## 踩坑
1. **权限分层**：ElevenLabs 的 key 权限细分——当前这把 key 能跑 STT 和 TTS，但 `voices`/`models` 读取报 401 缺权限；库音色 TTS 付费墙只对部分账号/音色触发。遇到 402 `paid_plan_required` 说明该音色需升级订阅或换 key
2. **鉴权头是 `xi-api-key`**，不是 `Authorization: Bearer`（跟其他家不同）
3. **STT 的 `model_id` 放 multipart 字段**，不是 URL 参数
4. **voice 是 voice_id 字符串**（如 `JBFqnCBsd6RMkjVDRZzb`），不是音色名；名字到 ID 的映射见脚本内 VOICES 字典
5. **srt 时间戳**要配合 `--verbose`，从 `words[]` 的 start/end（秒）换算

API 细节见 `references/api.md`。
