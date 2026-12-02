# Rime 语音 API 参考

## 主机与鉴权

| 用途 | 地址 |
|---|---|
| TTS Coda（旗舰） | `https://coda.api.rime.ai/` |
| TTS Mist v3（低延迟） | `https://mist.api.rime.ai/` |
| STT WebSocket | `wss://stt.api.rime.ai/ws` |
| STT gRPC | `stt.api.rime.ai:443` |
| voices / oov | `https://users.rime.ai` |
| textnorm | `https://optimize.rime.ai` |

鉴权：所有需鉴权请求 header `Authorization: Bearer <API_KEY>`。同一 key 覆盖 TTS 和 STT。voices 两个端点公开无需鉴权。

---

## 1. TTS — POST /（模型 host 根路径）

Host 选模型：coda.api.rime.ai=Coda，mist.api.rime.ai=Mist v3。响应是音频字节流，格式由 `Accept` 头决定。

### 请求体参数

| 参数 | 类型 | 默认 | 说明 |
|---|---|---|---|
| `text` | string | 必填 | 待合成文本，≤1000 字符 |
| `speaker` | string | 随机 | 音色 ID；省略则每次随机挑一个（任意语种） |
| `lang` | string | `en` | BCP47 tag。Coda: en/es/fr/pt/de/ja/ar/hi/it/nl；Mist v3: en/fr/de/es。也接受 3 字母旧码 eng/spa/fra 等 |
| `samplingRate` | number | 24000 | 采样率 Hz |
| `timeScaleFactor` | number | 1.0 | **>1 变慢，<1 变快**，范围 0.4~2.5（超出被钳制不报错） |
| `customLexicon` | object[] | — | 自定义读音，最多 500 条 `{spelling, pronunciation(X-SAMPA)}`；Coda 仅 en/de/es/fr/it/pt 支持 |
| `phonemizeBetweenBrackets` | bool | false | 内联发音控制，**仅英文 Mist v3**；Coda 忽略，非英文 Mist v3 报 invalid_input |

### Accept 音频格式

| 格式 | Accept | 说明 |
|---|---|---|
| Opus (WebM) | `audio/webm;codecs=opus` | 推荐，比 MP3 小 |
| Opus (OGG) | `audio/ogg;codecs=opus` | Opus + OGG 容器 |
| MP3 | `audio/mpeg` | 兼容性最好 |
| WAV | `audio/wav` | 无损 RIFF WAVE，16-bit LE PCM |
| PCM | `audio/L16` | **无头**裸 16-bit LE PCM |
| G.711 μ-law | `audio/PCMU` | 无头字节流 |

无 Accept 返回 400；`*/*` 或不识别的类型返回 WAV。旧别名 `audio/mp3`→`audio/mpeg`、`audio/pcm`→`audio/L16`、`audio/x-mulaw`→`audio/PCMU` 仍兼容。

### 响应

直接是音频字节（非 JSON）。脚本按 `Accept` 把字节写入文件。

---

## 2. STT — WebSocket `wss://stt.api.rime.ai/ws`

URL 不接受任何 query 参数（含 key）；key 放在 upgrade header `Authorization: Bearer <KEY>`。可选 `Sec-WebSocket-Protocol: rime.v1.json`（响应 JSON，默认）或 `rime.v1.binary`（Protobuf）。

### 音频格式

16 kHz、单声道、signed 16-bit little-endian PCM（headerless）。单条 `audio` 消息：base64 编码、解码后非空且偶数字节、≤64 KiB（推荐 3200 字节=100ms）、编码后 ≤96 KiB。总量 ≤16 MiB（约 8.7 分钟）。

### 会话消息

1. 客户端首条 `start`（upgrade 后 5 秒内）：
```json
{
  "start": {
    "outputContract": "STREAMING_OUTPUT_CONTRACT_REVISED_HYPOTHESES",
    "language": "en",
    "mode": "TRANSCRIPTION_MODE_WRITTEN",
    "contextTerms": ["Northwind Air", "FlexPlus"]
  }
}
```
- `outputContract`（必填）：`REVISED_HYPOTHESES`（每次返回完整转录，支持自动检测）/ `APPEND_FRAGMENTS`（每 5 秒一个 delta，必须显式 language）
- `language`（可选）：13 种语言 tag。`cmn`=普通话（zh/zh-TW 会解析为 cmn）；不支持粤语 yue。省略/传 `und` 启用自动检测
- `mode`（可选，默认 WRITTEN）：`WRITTEN` / `VERBATIM`（保留 filler，除 id 外 12 语种）/ `TAGGED`（带声音标签，仅 de/en/es/fr/it/nl）
- `contextTerms`（可选）：字符串数组，逗号连接后 ≤1024 UTF-8 bytes

2. 收到 `started`（含 requestId）后，客户端多次发音频：
```json
{"audio": "<base64 pcm chunk>"}
```
无需等待 started 即可发送。

3. 音频发完发一次：
```json
{"end": {}}
```
发完必须继续读，直到终态事件。

4. 服务端事件：
- `hypothesis`：`{"hypothesis":{"text":"...","revision":"1"}}` — 当前完整转录（REVISED_HYPOTHESES 合约）
- `delta`：`{"delta":{"text":"..."}}` — 追加片段（APPEND_FRAGMENTS 合约）
- `done`：`{"done":{"text":"...","language":{"tag":"en","source":"..."},"revision":"2"}}` — 最终转录
- `error`：`{"error":{"kind":"invalid_input","message":"...","requestId":"..."}}`
- `cancelled`：`{"cancelled":{}}`

`.kind` 取值：invalid_input / resource_exhausted / timeout / unavailable / cancelled / internal。以 kind 分支判断，不要依赖 message。

### 限制

| 项目 | 限制 |
|---|---|
| upgrade 后发 start | 5 秒 |
| 无音频间隔 | 15 秒 |
| 单 stream 总时长 | 120 秒（wall-clock） |
| 音频总量 | 16 MiB |
| 单条音频解码后 | ≤64 KiB |
| transcript 总量 | 1 MiB |

### 长音频

超过单 stream 时拆成多个 part（每个 <16MiB），用 APPEND_FRAGMENTS 合约，按 order 拼接各 stream 的 done.text，part 间用换行分隔。gRPC `Transcribe` 支持单个固定帧 WAV ≤16MiB/524s。

---

## 3. voices — GET（公开免费）

### 音色清单 `GET https://users.rime.ai/data/voices/all-v2.json`

结构：`{"coda": {"eng": ["astra","luna",...], "jpn": [...], ...}, "mistv3": {...}, "mistv2": {...}, "mist": {...}}`。按 modelId → 语言 → 音色名数组组织。

### 音色详情 `GET https://users.rime.ai/data/voices/voice_details.json`

654 条平铺数组，每条：
```json
{
  "speaker": "astra", "gender": "Female", "age": "Young Adult",
  "country": "US", "dialect": "Standard", "demographic": "White",
  "genre": ["Conversational, Customer Support, Narration"],
  "modelId": "coda", "lang": "eng", "language": "English",
  "description": "Bright, lively California, quick and expressive.",
  "styles": ["formal", "more energetic"], "flagship": true
}
```

---

## 4. oov — POST `https://users.rime.ai/oov`

请求 `{"text": "hello kubectl blorbify"}` → 响应 `["kubectl","blorbify"]`（词典外单词数组，空数组表示全部可发音）。

---

## 5. textnorm — POST `https://optimize.rime.ai/textnorm`

请求 `{"text": "Call me at 555-1234 on June 5th, 2026."}` → 响应 `{"normalized": "Call me at five five five, one two three four on june fifth, twenty twenty-six."}`。

---

## 模型与语种覆盖

| 模型 | modelId | 音色数 | 语种 |
|---|---|---|---|
| Coda（旗舰，2026-05） | coda | 313 | en/ar/nl/fr/de/hi/it/ja/pt/es（10 种） |
| Mist v3（低延迟，2026-03） | mistv3 | 78 | en/fr/de/es（4 种） |

Coda 313 音色分布：eng 185、spa 50、por 23、jpn 21、fra 12、ger 9、ara 6、ita 4、hin 2、nld 1。每个音色只服务一种语言。

入门音色：astra（女/活泼加州）、luna（女/明亮）、celeste（女）、orion、masonry（男/南方）、albion（男/英式）、cove（女/Mist v3）。

---

## 错误码

| 场景 | 表现 |
|---|---|
| 鉴权失败 | HTTP 401（users.rime.ai 带短文本 body；coda/mist host 空 body） |
| 无有效订阅/余额 | HTTP 401 `invalid subscription` / HTTP 402 prepaid credits 不足 |
| 参数错误 | HTTP 400（如缺 Accept、text/speaker/lang 不合法） |
| 文本超长 | HTTP 400（>1000 字符） |
| STT 鉴权失败 | WebSocket upgrade 401（空 body，`WWW-Authenticate: Bearer`） |
| STT 服务端错误 | `error.kind`：invalid_input / resource_exhausted / timeout / unavailable / cancelled / internal |

---

## 参考文档

- 首页/快速开始：https://docs.rime.ai/
- TTS 五分钟：https://docs.rime.ai/docs/quickstart-five-minute
- API 认证：https://docs.rime.ai/docs/api-authentication
- API cheat sheet：https://docs.rime.ai/docs/api-cheat-sheet
- Coda HTTP 参考：https://docs.rime.ai/api-reference/coda/http
- 模型对比：https://docs.rime.ai/docs/models
- 音色：https://docs.rime.ai/docs/voices
- STT 快速开始：https://docs.rime.ai/docs/stt/quickstart
- STT WebSocket 参考：https://docs.rime.ai/api-reference/stt/websockets
- voices/oov：https://users.rime.ai/data/voices/all-v2.json
