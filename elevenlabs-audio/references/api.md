# ElevenLabs 语音 API 参考（elevenlabs-audio）

整理自 https://elevenlabs.io/docs，2026-12-02 实测。Base URL `https://api.elevenlabs.io/v1`，鉴权头 `xi-api-key: <key>`（不是 Bearer）。

## 鉴权
所有请求带 `xi-api-key: <your_api_key>`。API Key 权限细分（`user_read` / `voices_read` / `models_read` 等），缺权限的接口返回 401 `missing_permissions`。

## STT 语音识别

`POST /v1/speech-to-text`，multipart/form-data。

- 字段 `model_id`：`scribe_v3`（最准，90+语种）/ `scribe_v2` / `scribe_v2_medical`
- 字段 `file`：音频文件
- 响应：
```json
{
  "language_code": "zho",
  "language_probability": 0.9938,
  "text": "识别文本",
  "words": [
    {"text": "你", "start": 0.34, "end": 0.44, "type": "word", "logprob": -0.03}
  ]
}
```
- `words[]` 的 start/end 单位是秒，可拼 SRT 字幕

## TTS 语音合成

`POST /v1/text-to-speech/{voice_id}`，header `Accept: audio/mpeg`，body：

```json
{
  "text": "Hello world.",
  "model_id": "eleven_v4",
  "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}
}
```

- 响应：音频二进制流（mp3）
- 可用模型：
  - `eleven_v4`：最富表现力，90+语种，10万字符上限
  - `eleven_v4_turbo`：实时，中位延迟~100ms
  - `eleven_multilingual_v2`：29语种，长文本最稳
  - `eleven_flash_v2_5`：低价快速，32语种
  - `eleven_v3`：戏剧化表现，70+语种
- 常用 voice_id：
  - Rachel `21m00Tcm4TlvDq8ikWAM`、Bella `EXAVITQu4vr4xnSDxMaL`、Elli `MF3mGyEYCl7XYWbV9V6O`
  - Adam `pNInz6obpgDQGcFmaJgB`、Antoni `ErXwobaYiN019PkySvjV`、George `JBFqnCBsd6RMkjVDRZzb`
  - Josh `TxGEqnHWrfWFTfGW9XjX`、Arnold `VR6AewLTigWG4xSOukaG`、Sam `yoZ06aMxZJJ28mfd3POQ`
- `output_format` 常用 `mp3_44100_128`
- 免费账号用库音色可能触发 402 `paid_plan_required`

## 音色克隆

`POST /v1/voices/add`，multipart/form-data：
- 字段 `name`：音色名
- 字段 `files`：一个或多个音频样本
- 响应 `{"voice_id": "..."}`，之后用作 TTS 的 `{voice_id}`

## 音色列表
`GET /v1/voices`，响应 `{"voices": [{"voice_id", "name", ...}]}`。需 `voices_read` 权限。

## 模型列表
`GET /v1/models`，响应模型数组。需 `models_read` 权限。

## 官方文档
- 文档首页：https://elevenlabs.io/docs
- 快速开始：https://elevenlabs.io/docs/eleven-api/quickstart
- 模型对比：https://elevenlabs.io/docs/overview/models
