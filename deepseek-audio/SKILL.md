---
name: deepseek-audio
description: DeepSeek 语音能力统一客户端。当用户要语音合成（TTS）、语音识别（ASR/转写），且涉及 DeepSeek 深度求索语音时使用。零依赖 Python CLI，纯标准库。音色 stella 女声 / tide 男声。
agent_created: true
---

# deepseek-audio — DeepSeek 语音能力

一个脚本 `scripts/deepseek_audio.py` 封装 DeepSeek 2 个语音能力，纯标准库零依赖。

## 何时使用
- 「用 DeepSeek 合成一段语音」「念这段文字」
- 「识别这段音频」「转成文字」

## 鉴权
`--api-key` > `scripts/config.json` > 环境变量 `DEEPSEEK_API_KEY`。config.json 已预置 key。

## 两个命令

### tts — 语音合成
```
python scripts/deepseek_audio.py tts --text "你好，欢迎使用" --voice stella --output out.wav
```
- `--voice stella`（女声，默认）/ `tide`（男声）
- `--format wav`（默认）/ `pcm`（24kHz 16位单声道，脚本自动补 WAV 头存盘）
- 音频流式返回，脚本一次性收齐写文件
- `--filter-markdown` 默认开启（朗读前去 Markdown）

### asr — 语音识别
```
python scripts/deepseek_audio.py asr --audio recording.wav
python scripts/deepseek_audio.py asr --audio recording.wav --verbose
```
- 输入：16位 PCM WAV 或 Ogg Opus
- 返回：`text`（识别文字）、`duration_ms`、`request_id`
- `--verbose` 打印时长和 request_id

## 实测记录（2026-12-02，真 key 跑通）
- tts：✅ wav 132KB，合成→ASR 回读一字不差
- asr：✅ 中文识别准确

## 踩坑
- TTS 音色只有两个：`stella` 女 / `tide` 男，没有更多选择
- `pcm` 格式返回的是裸 PCM，脚本已自动补 WAV 头
- ASR 只接受 16位 PCM WAV 或 Ogg Opus，其他格式需先转换

API 细节见 `references/api.md`。
