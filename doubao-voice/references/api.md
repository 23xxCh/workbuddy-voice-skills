# 豆包语音 API 参考

本文档记录各能力的 endpoint、鉴权、关键参数与官方 URL。基于火山引擎官方文档（快照：2026-12-02）。
凡是本工具未开通的能力，调用会返回明确的资源未授权错误，需到控制台开通。

## 鉴权体系

豆包语音有两套鉴权，注意区分：

- **新版控制台（推荐，本工具使用）**：只需 `X-Api-Key: <API Key>`（形如 UUID）。
- **旧版控制台（逐步下线）**：`X-Api-App-Key: <AppId>` + `X-Api-Access-Key: <Access Token>`。

通用可选头：
- `X-Api-Resource-Id`：资源号，决定调用哪个模型/能力。不匹配时报 55000000。
- `X-Api-Request-Id` / `X-Api-Request-Id`：随机 UUID，链路追踪用。
- `X-Api-Request-Id`（QPS 排查保留 `X-Tt-Logid` 响应头）。

## 能力一览

| 能力 | 协议 | Endpoint | Resource-Id |
|---|---|---|---|
| TTS 3.0 同步/流式 | HTTP | `POST https://voice.cn-beijing.volces.com/api/v3/text-to-speech/{voice_id}/streaming` | 无需（模型在 body 指定） |
| TTS 双向流式 | WSS | `wss://voice.cn-beijing.volces.com/api/v3/text-to-speech/{voice_id}/streaming-input` | 无需 |
| 音色查询 | HTTP | `POST https://voice.cn-beijing.volces.com/api/v3/tts/get_voice` | 无需 |
| 音色设计 | HTTP | `POST https://voice.cn-beijing.volces.com/api/v3/tts/voice_design` | 无需 |
| 声音复刻 | HTTP | `POST https://openspeech.bytedance.com/api/v3/tts/voice_clone` | `seed-icl-2.0` |
| 录音文件识别 | HTTP | `POST https://openspeech.bytedance.com/api/v3/auc/bigmodel/submit` + `/query` | `volc.seedasr.auc`（2.0）/ `volc.bigasr.auc`（1.0） |
| 机器翻译 | HTTP | `POST https://openspeech.bytedance.com/api/v3/machine_translation/matx_translate` | `volc.speech.mt` |
| 语音播客 | HTTP SSE | `POST https://openspeech.bytedance.com/api/v3/podcast/sse` | `volc.service_type.10050` |
| 语音播客(WS) | WSS | `wss://openspeech.bytedance.com/api/v3/sami/podcasttts` | `volc.service_type.10050` |
| 同声传译 | WSS | `wss://openspeech.bytedance.com/api/v4/ast/v2/translate` | `volc.service_type.10053` |
| 实时语音(TTS3双向流) | WSS | `wss://voice.cn-beijing.volces.com/api/v3/text-to-speech/{voice_id}/streaming-input` | 无需（用 X-Request-Id） |

## 1. 语音合成 TTS 3.0

请求头：`X-Api-Key`（必选）、`Content-Type: application/json`、`X-Request-Id`（可选）。
路径参数 `voice_id`：账号有权使用的音色 ID，仅支持 3.0 音色。

请求体关键字段：
- `text` / `ssml`：二选一。text 最长 10000 字符。
- `model_id`：默认 `doubao-seed-tts-3.0`。
- `language_code`：默认 `auto`。⚠️ `zh-CN` 在北京区域报 `Unsupported language_code`，省略即可。
- `output_format`：`{format: mp3|pcm|ogg_opus, sample_rate: 8000..48000, bit_rate: 64000|160000}`。
- `voice_settings`：`{speed: 0.5-2.0, volume: 0.5-2.0, pitch: -12..12, instructions: [], similarity_boost, dialect_boost}`。
- `enable_subtitle`：开启字词级时间戳（alignment 事件）。
- `session_id`：多轮上下文关联。
- `text_normalization` / `enable_markdown_filter` / `silence_duration` 等。

响应：JSONL 流（HTTP 200，Content-Type text/plain）。事件顺序：
```
{"event":"ready","session_id":"..."}
{"event":"audio","audio":"<base64 chunk>"}   // 可多段
{"event":"alignment",...}                     // 若开启字幕
{"event":"final","is_final":true,"reason":"TTS_STREAM_FINAL_REASON_CLOSED"}
```
出错时 error 事件含 `type` / `code` / `message`。

官方：https://docs.volcengine.com/docs/doubao-voice/seed-tts-3-0-http-streaming

## 2. 音色库 / 音色查询 / 音色设计

- 音色列表（3.0）：https://docs.volcengine.com/docs/doubao-voice/voice-list-3-0-1
- 音色查询 `get_voice`：`POST .../tts/get_voice`，body `speaker_id`（或 `speaker_id=custom_speaker_id` + `custom_speaker_id=<名称>`）。
  响应含 `status`（2/4 可合成）、`available_training_times`、`speaker_status[].model_type`（3.0 对应 5）、`demo_audio`（1 小时有效）。
  官方：https://volcengine.com/docs/doubao-voice/seed-tts-3-0-voice-query
- 音色设计 `voice_design`：`speaker_id`（S_ 开头预付费音色）、`text`（≤300 字）、`prompt`（text_prompt / image_prompt）。
  官方：https://www.volcengine.cn/docs/doubao-voice/seed-tts-3-0-voice-design-api

## 3. 声音复刻

`POST https://openspeech.bytedance.com/api/v3/tts/voice_clone`，Resource-Id `seed-icl-2.0`。
- body：`speaker_id`、`audio{data(base64), format}`、`language`（0 中文 / 1 英文 / ...）、`text`（参考文本）、
  `extra_params{demo_text, enable_audio_denoise, disable_volume_normalization}`。
- 自定义音色：`speaker_id` 传固定值 `custom_speaker_id`，实际名称放 `custom_speaker_id` 字段。
- 命名：8~256 字符，字母开头，仅数字/字母/`-`/`_`；`S_`/`ICL_`/`MIX_` 等为保留前缀。
- ⚠️ 首次调用合成接口即"转正"并收音色槽位费，务必先试听再正式合成。
- 状态：0 未找到 / 2 成功 / 4 已激活时可合成。

官方：https://www.volcengine.com/docs/doubao-voice/tone-training-http

## 4. 语音识别（录音文件）

两阶段：
1. 提交 `POST https://openspeech.bytedance.com/api/v3/auc/bigmodel/submit`
   body：`{url: "音频URL"}`；支持 ≤512MB、≤5 小时、wav/mp3/ogg。
2. 查询 `POST .../auc/bigmodel/query` body：`{id: "任务ID"}`。
   code：1000 完成 / 1001、1002 处理中。

模型版本：
- `volc.seedasr.auc`：豆包录音文件识别 2.0（推荐）
- `volc.bigasr.auc`：1.0（历史）
- 极速版/闲时版已控制台下线，存量用户可用。

官方：https://volcengine.com/docs/6561/2606791
接入必读：https://volcengine.com/docs/doubao-voice/access-must-read-1

## 5. 机器翻译

`POST https://openspeech.bytedance.com/api/v3/machine_translation/matx_translate`，Resource-Id `volc.speech.mt`。
body：
```json
{"source_language":"zh","target_language":"en","text_list":["文本1","文本2"]}
```
语言代码 ISO 639-1 / BCP-47：zh/en/ja/ko/fr/de/es/pt/hi/zh-Hant 等 32 种。
官方：http://docs.volcengine.com/docs/6561/2306735

## 6. 语音播客

`POST https://openspeech.bytedance.com/api/v3/podcast/sse`，Resource-Id `volc.service_type.10050`。
头：`X-Api-Key`、`X-Api-Resource-Id`、`Content-Type: application/json`、`Accept: text/event-stream`、`X-Api-Request-Id`（可选）。

body `action`：
- `0`：根据 `input_text` 或 `input_info.input_url` 总结生成（二者至少一项，优先 input_text）。
- `3`：根据 `nlp_texts[{text,speaker}]` 对话文本直接合成（单轮 ≤300 字，合计 ≤10000）。
- `4`：根据 `prompt_text` 话题联网生成。

发音人：`speaker_info.speakers` 指定 2 位；播客专属音色：
- 黑猫侦探社咪仔：`zh_female_mizaitongxue_v2_saturn_bigtts` + `zh_male_dayixiansheng_v2_saturn_bigtts`
- 刘飞和潇磊：`zh_male_liufei_v2_saturn_bigtts` + `zh_male_xiaolei_v2_saturn_bigtts`

SSE 流要持续读取，HTTP 200 仅表示连接建立。
官方：https://www.volcengine.com/docs/DoubaoVoice/podcast
必读：https://volcengine.com/docs/DoubaoVoice/podcast_mustread

## 7. 同声传译

WSS：`wss://openspeech.bytedance.com/api/v4/ast/v2/translate`，Resource-Id `volc.service_type.10053`（官方当前固定值）。
- 豆包同声传译大模型 2.0，端到端架构。
- 模式：S2T（语音→翻译文本）、S2S（语音→翻译语音，可用原音色或指定音色）。
- 支持 48 语种 + 9 种中文方言；源/目标至少一个为中文或英文。
- 二进制协议，需官方 protos + ast_python_client 示例。
官方：https://docs.volcengine.com/docs/doubao-voice/simultaneous-interpretation

## 8. 实时语音 / 实时音视频

端到端实时语音模型，WebSocket 双向流式二进制协议（ASR+LLM+TTS 编排）。
参考：https://github.com/bytedance/agentkit-samples/tree/main/python/01-tutorials/01-agentkit-runtime/realtime_voice

## 控制台相关接口（扩展）

音色管理、API Key 管理、服务管理、资源订单、用量配额查询均有 API。
官方总览：https://volcengine.com/docs/6561/163032

## 错误码速查

- `55000000 resource ID is mismatched with speaker related resource`：资源号与音色不匹配 / 音色 ID 不合法（非账号音色库真实 ID）/ 音色过期 / 无权限。
- `45000030 [resource_id=volc.megatts.timbre] requested resource not granted`：音色服务/音色槽位未授权。
  声音复刻三接口（voice-clone/design/query）依赖此资源。需在控制台开通「声音复刻模型 2.0」后
  **再单独开通「音色服务」**（后付费）或购买预付费音色槽位；并确认 Key 与开通的项目一致（默认 default）。
  官方：https://www.volcengine.com/docs/6561/1167802
- `requested resource not granted`：该 Key 未开通此能力。
- `Unsupported language_code ... in this region`：语种代码在该区域不支持，省略用 auto。
- `45001107 SpeakerID未找到`：音色不存在 / 已删除。
- HTTP 401 `invalid_api_key`：Key 无效或缺失。
- HTTP 402 `insufficient_credits`：余额不足。
