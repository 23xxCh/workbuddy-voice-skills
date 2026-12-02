# 阶跃星辰 StepFun 语音 API 参考（stepfun-audio）

整理自 https://platform.stepfun.com/docs，2026-12-02 实测。Base URL `https://api.stepfun.com/v1`，鉴权 `Authorization: Bearer <key>`，OpenAI 兼容风格。

## TTS 语音合成

`POST /v1/audio/speech`，body：

```json
{
  "model": "step-tts-mini",
  "input": "要合成的文本（≤1000字符）",
  "voice": "cixingnansheng",
  "response_format": "mp3",
  "sample_rate": 24000,
  "speed": 1.0,
  "volume": 1.0
}
```

- 模型：`stepaudio-3-tts`、`stepaudio-2.5-tts`、`step-tts-2`、`step-tts-mini`
- `response_format`：wav/mp3/flac/opus/pcm，默认 mp3
- `sample_rate`：8000/16000/22050/24000/48000，默认 24000
- `speed` 0.5~2、`volume` 0.1~2
- `text_normalization`：`standard` / `enhanced`（数字/单位读法）
- `instruction`：全局自然语言指导，仅 stepaudio-2.5/3-tts 生效（2.5≤200字，3≤500字）
- `voice_label`：`{"emotion": "高兴"}` / `{"style": "温柔"}` / `{"language": "粤语"}`，三选一；仅 step-tts-2/mini 支持，stepaudio-2.5/3-tts 传了会报错
- 括号 `(...)` 内内容作为指令不发音（stepaudio-2.5/3-tts）
- `stream_format`：`audio`（默认二进制）/ `sse`；SSE 事件 `speech.audio.delta`（base64分片）/ `speech.audio.done` / `[DONE]`
- `return_url`：true 时返回 JSON（url 12小时有效）；`timestamp`：true 开词级时间戳（需配合 return_url 或 sse）
- 响应：默认音频二进制流

常用音色 voice_id：cixingnansheng(磁性男声)、qingshunvsheng(轻熟女声)、qingjuannvsheng(清隽女声)、tianrunnvsheng(甜润女声)、xiaoyue(小跃)、boyinnansheng(播音男声)、wenrounvsheng(温柔女声)、Lisa、Nick、Jake 等 60+。详见 SKILL.md 的 voices 命令。

## ASR 语音识别

`POST /v1/audio/transcriptions`，multipart/form-data：
- `model`：`step-asr` / `stepaudio-2.5-asr` / `stepaudio-2.5-asr-stream`（WebSocket）
- `file`：音频文件
- 响应 `{"text": "识别文本", ...}`

## 音色复刻（两步）

**1) 上传文件**：`POST /v1/files`，multipart
- `purpose`: `storage`
- `file`: mp3/wav，时长 5~18 秒
- 响应 `{"id": "file-xxx", ...}`

**2) 复刻音色**：`POST /v1/audio/voices`，JSON
```json
{"file_id": "file-xxx", "model": "step-tts-mini", "text": "样本对应文本"}
```
- 响应 `{"id": "音色ID", "object": "audio.voice", "duplicated": false}`
- 音色 id 用于 TTS 的 `voice` 参数，绑定创建时的 model

## 模型能力一览
- StepAudio 3 Realtime：全双工实时对话（WebSocket）
- StepAudio 3 TTS：真人级说话表现，超低延迟流式
- StepAudio 3 Gen：综合音频创作（多角色+音效+音乐）
- StepAudio 3 Music：歌词成歌/纯音乐
- StepAudio 3 ASR：语境理解，99%无语音测试准确率
- Step TTS 2 / Mini：11情绪17风格，10秒样本复刻
- Step ASR / 2.5 ASR：语音识别

## 官方文档
- 语音模型列表：https://platform.stepfun.com/docs/zh/guides/models/audio
- TTS API：https://platform.stepfun.com/docs/zh/api-reference/audio/create-audio
- ASR API：https://platform.stepfun.com/docs/zh/api-reference/audio/transcriptions
- 音色复刻 API：https://platform.stepfun.com/docs/zh/api-reference/audio/create-voice
- 音色/声音指南：https://platform.stepfun.com/docs/zh/guides/developer/tts
