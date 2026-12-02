# DeepSeek 语音 API 参考（deepseek-audio）

整理自 https://api-docs.deepseek.com/zh-cn/api/tts/ 与 /zh-cn/api/asr/，2026-12-02 实测。
Base URL `https://api.deepseek.com`，鉴权 `Authorization: Bearer <API-Key>`。

## TTS 语音合成

`POST /v1/tools/tts`，Content-Type application/json，音频流式返回。

```json
{
  "text": "要朗读的文本（不能为空）",
  "voice_id": "stella",
  "format": "wav",
  "filter_markdown": true
}
```

- `voice_id`：`stella`（女声，默认）/ `tide`（男声）
- `format`：`wav`（默认，audio/wav）/ `pcm`（24kHz 16位有符号单声道裸 PCM，audio/pcm）
- `filter_markdown`：默认 true，朗读前去除 Markdown 格式
- 响应：直接是音频二进制流（wav 或 pcm）
- 分段输入场景：WebSocket 连 `wss://api.deepseek.com/v1/tools/tts`（详见官方指南）

## ASR 语音识别

`POST /v1/tools/asr`，multipart/form-data。

- 字段 `file`（binary，required）：16 位 PCM WAV 或 Ogg Opus
- 整段音频一次上传，返回完整结果
- 响应：
```json
{
  "request_id": "xxx",
  "text": "识别出的文本",
  "duration_ms": 3240
}
```

## 官方文档
- TTS：https://api-docs.deepseek.com/zh-cn/api/tts/
- ASR：https://api-docs.deepseek.com/zh-cn/api/asr/
- TTS 指南：https://api-docs.deepseek.com/zh-cn/guides/tts/
- ASR 指南：https://api-docs.deepseek.com/zh-cn/guides/asr/
