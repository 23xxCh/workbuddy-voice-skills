# 云知声 Unisound MaaS 音频 API 参考

Base URL：`https://maas-api.unisound.com/v1`
鉴权：所有请求 header `Authorization: Bearer <API_KEY>`
WebSocket 网关：`wss://maas-api.unisound.com`

---

## 1. 同步语音合成 TTS（WebSocket）

**连接**：`wss://maas-api.unisound.com/v1/ws/tts?model=u2-tts[&trace_id=xxx]`

握手 header：`Authorization: Bearer <key>`、`Connection: Upgrade`、`Upgrade: websocket`

会话流程：建连 → 发文本帧 `start` → 收二进制音频帧 + 文本控制帧 → `end=true` 结束。

### start 帧（扁平 JSON）

```json
{
  "type": "start",
  "sid": "可选会话ID，原样回传",
  "text": "待合成文本，<500 字符",
  "voice_setting": {
    "voice_id": "cn_male_chenyu",
    "speed": 50,
    "volume": 50,
    "pitch": 50,
    "bright": 50,
    "emotion": "happy",
    "language": "zh",
    "dialect": "default"
  },
  "pronunciation_dict": {
    "tone": ["水泊梁山/水泊<py>po1</py>梁山"]
  },
  "audio_setting": {
    "audio_sample_rate": 32000,
    "format": "mp3",
    "channel": 1
  }
}
```

- `voice_setting.speed/volume/pitch/bright`：0-100，默认 50
- `emotion`：happy/angry/depressed/whisper/loudly/neutral（仅 cn_male_chenyu + zh + default）
- `language`：zh/ja/ko/th/vi/id/ms/my/lo/km/tl/en，默认 zh
- `dialect`：default/yueyu/sichuan，默认 default
- `audio_setting.audio_sample_rate`：8000/16000/24000/32000，默认 32000
- `audio_setting.format`：mp3/pcm，默认 mp3

### 响应

- 二进制帧：音频分片（非 base64），按序拼接
- 文本控制帧：`{"sid":"...", "base_resp":{"status_code":0,"status_msg":"success"}, "end":true}`

错误码：100001 参数错误、204001 敏感词、204008 空闲超时(30s)、204011 未/重复 start、204099 内部错误。

### 音色参数支持表

| 音色 | 语种 | 方言 | speed | volume | pitch | bright |
|---|---|---|---|---|---|---|
| cn_female_xiaodi_warm | zh | default | ✓ | ✓ | ✓ | ✓ |
| cn_male_chenyu | zh | default | ✗ | ✓ | ✓ | ✓ |
| cn_male_chenyu | zh | yueyu/sichuan | ✓ | ✓ | ✓ | ✓ |
| cn_male_chenyu | tl | default | ✗ | ✗ | ✗ | ✗ |
| en_male_johnny / en_female_jane | en | default | ✓ | ✓ | ✓ | ✓ |
| cn_male_chenyu_robot/elderly/steady/fluent | zh | default | ✗ | ✓ | ✓ | ✓ |
| cn_female_shasha | zh/ja/ko/th/vi/id | default | ✗ | ✓ | ✓ | ✓ |
| cn_female_shasha | km | default | ✗ | ✗ | ✗ | ✗ |
| cn_female_jiajia | zh | default | ✗ | ✓ | ✓ | ✓ |
| cn_female_jiajia | id/ms/my/lo | default | ✗ | ✗ | ✗ | ✗ |
| cn_female_ruolin | zh | default | ✗ | ✓ | ✓ | ✓ |

### 自定义发音标签

数字类 `<value>`（数值读法）、`<code>`（编码读法）、`<tel>`（电话读法）；注音 `<py>po1</py>`、姓名 `<pname>`；断句 `<word>`、`<phrase>`；英文 `<letter>`；停顿 `<mute>300</mute>`；替换 `<sub alias="毫米汞柱">mmHg</sub>`。

---

## 2. 一句话语音识别 ASR（WebSocket）

**连接**：`wss://maas-api.unisound.com/v2/ws/asr/oneshot?model=u2-asr[&trace_id=xxx]`

会话流程：建连 → 发 `start` → 循环发二进制音频帧（非 base64）→ 发 `end` → 收结果至 `end=true`。

### start 帧

```json
{
  "type": "start",
  "request_id": "trace-001",
  "format": "pcm",
  "sample": "16k",
  "variable": "false",
  "punctuation": "true",
  "post_proc": "true",
  "server_vad": "false",
  "context": "请识别客服通话",
  "hotwords": ["云知声"]
}
```

布尔字段传字符串 `"true"`/`"false"`。支持格式：pcm/opus/speex/amr/adpcm，服务端统一解码为 PCM 16kHz。

### 响应 ResultVO

```json
{"base_resp":{"status_code":0,"status_msg":"success"},
 "sid":"trace-001","type":"variable","text":"你好","showText":"你好","end":false}
```
```json
{"base_resp":{"status_code":0,"status_msg":"success"},
 "sid":"trace-001","type":"fixed","text":"你好世界。","showText":"你好世界。",
 "end":true,"language":"zh-CN"}
```

`type=variable` 中间结果，`type=fixed` 稳态，`end=true` 会话结束。

- 支持 24 语种（zh/en/ar/de/es/fr/id/ja/ko/pt/ru/tr/vi/th/it/ms/km/lo/my/tl/藏/哈萨克/蒙古/维）
- 支持 12 方言（粤语/长沙/客家/闽南/南昌/山西/苏州/上海/济南/四川/武汉/北方官话）
- 时长上限：中文/英文约 60s，其他语种约 25s

---

## 3. 异步长音频转写（HTTP）

支持 mp3/opus/wav/amr/m4a/ogg，时长 1s~5 小时，≤1GB。带说话人分离、时间戳、热词、上下文。

### 创建任务 `POST /v1/audio/asr/tasks`

```json
{
  "file_id": 871009177767936,
  "model": "u2-asr",
  "format": "mp3",
  "sample_rate": 16000,
  "enable_itn": true,
  "channel": 1,
  "enable_speaker": false,
  "language": "zh-CN",
  "context": "上下文信息（≤500字）",
  "hotwords": ["元宇宙", "区块链"]
}
```

`file_id` 与 `file_url` 二选一。其他可选：`enable_auto_lang`、`speaker_num`、`speaker_ids`、`word_info`、`text_smoothing`。

响应：`{"task_id":"task_xxx","base_resp":{"status_code":0,"status_msg":"success"}}`

### 查询任务 `GET /v1/audio/asr/tasks/{task_id}`

状态 `status`：Waiting / Processing / **Success** / Failed（大小写敏感）。

响应：
```json
{
  "status": "Success",
  "duration": 12345,
  "results": [
    {"speaker":"0","start":0,"end":2300,"index":0,"text":"你好，","text_length":3,
     "word_info":[{"w":"你好","b":0,"e":800}]}
  ],
  "base_resp":{"status_code":0,"status_msg":"success"}
}
```

`results[].text` 为段落文本，`speaker` 为说话人编号/声纹 ID。

---

## 4. 声音克隆（HTTP，两步）

### 4.1 上传样本 `POST /v1/files/upload`

multipart/form-data：`purpose=voice_clone` + `file=<wav>`。
样本要求：单声道 wav，5 秒~2 分钟（推荐 5-15 秒）。

响应：`{"file":{"file_id":871009177767936,"bytes":213836,"created_at":1774268796,"filename":"test.wav","purpose":"voice_clone"},"base_resp":{"status_code":0,"status_msg":"success"}}`

其他 purpose：`prompt_audio`（风格音频）、`t2a_async_input`、`a2t_async_input`、`ocr_async_input`。

### 4.2 克隆 `POST /v1/audio/voices/clone`

```json
{
  "file_id": 871009177767936,
  "voice_id": "my-voice-001",
  "model": "u2-tts-clone",
  "clone_prompt": {"prompt_audio": 443323177767936, "prompt_text": "风格音频对应文本"},
  "text": "试听文本"
}
```

`voice_id`：字母开头，8-64 字符，仅字母/数字/`-`/`_`，末位不能是 `-`/`_`。

响应：`{"input_sensitive":false,"input_sensitive_type":0,"demo_audio":"https://...","base_resp":{"status_code":0,"status_msg":"success"}}`

---

## 5. 音色设计（HTTP）

`POST /v1/audio/voices/design`

```json
{
  "prompt": "讲述悬疑故事的播音员，声音低沉富有磁性。",
  "preview_text": "夜深了，古屋里只有他一人...（15-100 汉字）",
  "voice_id": "my-custom-voice-id"
}
```

`voice_id` 不传则自动生成 `ttv-voice-{yyyyMMddHHmmss}-{8位随机}`。

响应：`{"voice_id":"ttv-voice-xxx","trial_audio":"https://...","base_resp":{"status_code":0,"status_msg":"success"}}`

错误码：100001 参数、100003 voice_id 重复、100004 敏感内容、100101 鉴权失败、100501 RPM 限流。

---

## 6. 系统音色表（11 个）

| 音色 ID | 名称 | 语种 | 方言 | 备注 |
|---|---|---|---|---|
| cn_male_chenyu | 晨宇 | 中文/菲律宾语 | 粤语、四川话、默认 | 唯一支持情绪 |
| cn_male_chenyu_robot | 晨宇机器人特效 | 中文 | - | |
| cn_male_chenyu_elderly | 晨宇苍老 | 中文 | - | |
| cn_male_chenyu_steady | 晨宇沉稳 | 中文 | - | |
| cn_male_chenyu_fluent | 晨宇流利 | 中文 | - | |
| cn_female_shasha | 莎莎 | 中文/日/韩/泰/越/印尼/柬埔寨 | - | 多语种 |
| cn_female_jiajia | 佳佳 | 中文/印尼/马来/缅甸/老挝 | - | |
| cn_female_ruolin | 若琳 | 中文 | - | |
| cn_female_xiaodi_warm | 晓迪温暖 | 中文 | - | 参数全支持 |
| en_male_johnny | Johnny | 英语 | - | |
| en_female_jane | Jane | 英语 | - | |

---

## 通用错误码

| 码 | 含义 |
|---|---|
| 0 | 成功 |
| 100001 | 参数错误 |
| 100003 | voice_id 重复 |
| 100004 | 敏感内容 |
| 100101 | 鉴权失败 |
| 100301 | 路径错误 |
| 100501 | RPM 限流 |
| 100999 | 内部错误 |
| 101999 | 服务内部错误（上传） |
| 204001 | 文本含敏感词（TTS） |
| 204008 | 连接空闲超时 30s |
| 204011 | 未 start 或重复 start |
| 204099 | 服务内部错误（TTS） |

## 参考文档

- 接口概览：https://maas.unisound.com/docs/api/overview
- 同步 TTS：https://maas.unisound.com/docs/api/speech/t2a-sync
- 一句话 ASR：https://maas.unisound.com/docs/api/transcribe/oneshot
- 异步转写：https://maas.unisound.com/docs/api/transcribe/start
- 声音克隆：https://maas.unisound.com/docs/api/voice-design/voice-clone
- 音色设计：https://maas.unisound.com/docs/api/voice-design/design
- 文件上传：https://maas.unisound.com/docs/api/file-management/upload
