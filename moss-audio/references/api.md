# 模思 MOSS 音频 API 参考

## 基础信息

- Base URL：`https://api.mosi.cn`（控制台/文档站在 `https://platform.moss.cn`）
- 鉴权：`Authorization: Bearer <api_key>`
- 官方文档：https://platform.moss.cn/docs/getting-started/quickstart
- 接口参考：
  - 单人语音：https://platform.moss.cn/docs/reference/speech
  - 音色列表：https://platform.moss.cn/docs/reference/voices-list
  - 创建音色（克隆）：https://platform.moss.cn/docs/reference/voices-create
  - 音色生成（设计）：https://platform.moss.cn/docs/reference/voice-generations
  - 音频转写：https://platform.moss.cn/docs/reference/transcriptions
  - 多人语音：https://platform.moss.cn/docs/reference/speakers

## 语音相关模型清单

| Model ID | 用途 | Endpoint | 计费 |
|---|---|---|---|
| `moss-tts-2.0-flash-preview` | 单人 TTS（最新） | `/v1/audio/speech` | ¥1.20/万字符 |
| `moss-tts-1.5-flash` | 单人 TTS（推荐） | `/v1/audio/speech` | ¥1.20/万字符 |
| `moss-tts-1.0-pro` | 单人 TTS | `/v1/audio/speech` | ¥1.20/万字符 |
| `moss-ttsd-1.0` | 多人对话合成 | `/v1/audio/speech/speakers` | ¥1.20/万字符 |
| `moss-voice-generator-1.0` | 音色/语音生成 | `/v1/audio/voice/generations` | ¥1.20/万字符 |
| `moss-transcribe-diarize-pro` | 多说话人转写 | `/v1/audio/transcriptions` | ¥1.20/小时 |

快照 model ID（用于复现固定版本）：在稳定 ID 后加日期，如 `moss-tts-2.0-flash-preview-2026-11-04`。

## 单人语音合成 `POST /v1/audio/speech`

```json
{
  "model": "moss-tts-2.0-flash-preview",
  "input": "欢迎使用 MOSS API。[pause 0.8s]现在开始生成语音。",
  "voice_id": "<音色ID>",
  "response_format": "mp3",
  "delivery_method": "url"
}
```
- `input` 必填：目标文本。flash 系列支持 `[pause 0.1s]`~`[pause 10.0s]` 停顿语法
- `voice_id` 必填：来自音色列表/创建音色/MOSS Create 音色库；**不接受 voice_url/voice_data/内联音频**
- `language` 可选：仅 flash 系列，填语言全称 `Chinese`/`English`（不翻译文本），不填自动检测
- `response_format`：流式必须 `pcm`；非流式可 mp3/wav/flac/ogg 等
- `delivery_method`：`url`（返回 JSON 带临时音频 URL）或默认（直接返回音频二进制）
- 可用 `stream=true`（SSE/PCM）、`async=true`（异步任务）
- 响应（url 交付）：`{"status":"SUCCESS","url":"https://...","usage":{...}}`

## 音色列表 `GET /v1/audio/voices`

查询参数：`limit`（默认20，最大150）、`offset`、`after`（游标）、`status`。
响应：`{"object":"list","data":[{"id":"...","name":"...","created_at":...}],"has_more":true,"next_cursor":"..."}`

## 创建音色（克隆）`POST /v1/audio/voices`

multipart/form-data：
- `audio_sample` 必填 file：wav/mp3/m4a/flac，≤10MB，≤30 秒
- `name` 可选：音色名称
响应：`{"id":"<voice_id>","object":"audio.voice","name":"...","created_at":...}`
注意：只接受 multipart 文件，不接受 JSON/文件ID/URL/base64。

## 音色生成（设计）`POST /v1/audio/voice/generations`

```json
{
  "model": "moss-voice-generator-1.0",
  "input": "欢迎来到今晚的节目。",
  "instruction": "一个温柔、自然、略带微笑感的年轻女声",
  "delivery_method": "url",
  "response_format": "mp3"
}
```
- `input` 必填：要生成的语音文本（`text` 是兼容别名）
- `instruction` 必填：声音风格/年龄/情绪/语速描述
- `create_voice=true`（仅 delivery_method=url）：同时创建音色，结果返回 voice_id

## 音频转写 `POST /v1/audio/transcriptions`

multipart（本地文件）：
```bash
curl -X POST "https://api.mosi.cn/v1/audio/transcriptions" \
  -H "Authorization: Bearer $MOSS_API_KEY" \
  -F "model=moss-transcribe-diarize-pro" \
  -F "file=@./audio.mp3" \
  -F "response_format=json"
```
- 输入源四选一：`file`（multipart，≤512MB）/ `file_id` / `url` / `audio_url`；不支持 base64
- 支持 14 种格式：AAC/AMR/FLAC/M4A/ALAC/MOV/MP3/MP4/MPG/OGG/OPUS/WAV/WebM/WMA
- `diarize=true`：说话人分离（含时间戳）
- `keyterms`：热词数组（≤20 个，每个 ≤30 字符）
- `response_format`：json/text/verbose_json/diarized_json
- 响应：`{"text":"转写内容","usage":{"type":"duration","seconds":...}}`

## 多人语音合成 `POST /v1/audio/speech/speakers`

```json
{
  "model": "moss-ttsd-1.0",
  "speakers": [
    {"id": "speaker_a", "voice_id": "<ID_A>"},
    {"id": "speaker_b", "voice_id": "<ID_B>"}
  ],
  "segments": [
    {"speaker": "speaker_a", "text": "你好，最近怎么样？"},
    {"speaker": "speaker_b", "text": "挺好的，谢谢！"}
  ],
  "response_format": "mp3",
  "delivery_method": "url"
}
```
- 需带请求头 `Platform: moss-platform`
- `speakers[].id` 与 `segments[].speaker` 对应
- 双说话人零样本音色克隆，最长 40 分钟音频
- 两个 voice_id 用不同的，对话效果才明显

## 计费

按量计费（人民币/积分，六折优惠见官网）：
- TTS/TTSD/音色生成：¥1.20/万字符（24 积分/万字符）
- 转写：¥1.20/小时（24 积分/小时）
- 账单：https://platform.moss.cn/app/ （控制台用量页）

## 错误码

- `404 voice_not_found`：voice_id 不存在/不可用
- `400`：流式与其他参数组合不支持、热词格式错误、输入源组合非法
- 限流：RPM 70 次/分钟，RPD 30000 次/天（共享）
