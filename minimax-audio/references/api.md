# MiniMax 海螺语音 API 参考

Base URL（国内版）：`https://api.minimax.cn/v1`
鉴权：所有请求 header `Authorization: Bearer <API_KEY>`
国际版 `https://api.minimax.io/v1` 是另一套账号，国内 key 不通。

---

## 1. 同步语音合成 POST /v1/t2a_v2

```json
{
  "model": "speech-2.8-hd",
  "text": "今天是不是很开心呀(laughs)，当然了！",
  "stream": false,
  "voice_setting": {
    "voice_id": "male-qn-qingse",
    "speed": 1, "vol": 1, "pitch": 0, "emotion": "happy"
  },
  "audio_setting": {
    "sample_rate": 32000, "bitrate": 128000, "format": "mp3", "channel": 1
  },
  "pronunciation_dict": {"tone": ["处理/(chu3)(li3)", "危险/dangerous"]},
  "language_boost": "auto",
  "subtitle_enable": false,
  "output_format": "hex"
}
```

### 参数

- `model`：speech-2.8-hd / speech-2.8-turbo / speech-2.6-hd / speech-2.6-turbo / speech-02-hd / speech-02-turbo / speech-01-hd / speech-01-turbo
- `text`：<10000 字符（>3000 建议流式）；停顿标记 `<#x#>`（x 秒，0.01-99.99）；行内注音 `(拼音)`/`(IPA)`；语气词标签仅 speech-2.8 系列
- `stream`：默认 false
- `voice_setting.voice_id`：必填，音色 ID
- `voice_setting.speed`：0.5-2（默认 1）；`vol`：0-2（默认 1）；`pitch`：-12~12（默认 0）；`emotion`：happy/sad/angry/surprised/neutral/fear/hate/fluent/whisper 等
- `audio_setting.format`：mp3/wav/flac；`sample_rate`：默认 32000；`bitrate`：默认 128000；`channel`：1
- `language_boost`：Chinese / Chinese,Yue / English / Japanese / Korean / auto 等 40+ 语种
- `output_format`：hex（默认，音频 hex 编码）/ url（24 小时有效，仅非流式）

### 响应

```json
{
  "data": {"audio": "<hex编码>", "status": 2, "subtitle_file": "..."},
  "extra_info": {"audio_length": 9900, "audio_sample_rate": 32000, "audio_size": 160323,
                 "bitrate": 128000, "word_count": 52, "usage_characters": 26,
                 "audio_format": "mp3", "audio_channel": 1},
  "trace_id": "...",
  "base_resp": {"status_code": 0, "status_msg": "success"}
}
```

音频解码：`bytes.fromhex(data.audio)`。

### 语气词标签（仅 speech-2.8-hd/turbo）

laughs, chuckle, coughs, clear-throat, groans, breath, pant, inhale, exhale, gasps, sniffs, sighs, snorts, burps, lip-smacking, humming, hissing, emm, sneezes

---

## 2. 语音识别 POST /v1/speech_to_text

multipart/form-data：`file=<音频>` + `model=asr-1.0` + 可选 `response_format` / `stream`。
header `language` 可指定语种（zh/yue/ja/ko/en/...）。

### 规格

- 模型：`asr-1.0`
- 格式：wav/aiff/flac/alac(m4a)/mp3/aac/opus/ogg（不支持裸 PCM）
- 单次 ≤500 秒、≤50MB；建议单声道 16k
- 语种不传则自动混合识别；支持 zh/yue/ja/ko/th/vi/id/ms/fil/en/fr/de/es/it/pt/pl/ru/uk/ar/tr

### 返回格式 response_format

| 值 | 内容 |
|---|---|
| json（默认） | `text` + `duration` + `trace_id` |
| verbose_json | 加 `n_speakers` + `segments[]`（speaker/start/end/text） |
| srt | 标准 SRT 字幕文本 |
| vtt | WebVTT 字幕文本 |

verbose_json / srt / vtt **不能与 stream=true 同用**。

### 响应示例（verbose_json）

```json
{
  "text": "嘎嘎会，可以，这把稳了。",
  "duration": 12.744,
  "n_speakers": 2,
  "segments": [
    {"id":0,"start":0.1,"end":1.66,"speaker":"S1","text":"嘎嘎会，可以，这把稳了。"},
    {"id":1,"start":2.0,"end":6.10,"speaker":"S2","text":"来检查一下，读下题。"}
  ],
  "trace_id": "..."
}
```

### 流式（stream=true，仅 json）

SSE，`data: <json>` 逐行：`{"index":0,"delta":"实际上","finish":false}`，终止事件 `{"index":2,"delta":"","finish":true,"duration":26.325}`。

### 错误（OpenAI 风格）

`{"type":"error","error":{"type":"insufficient_balance_error","message":"...","http_code":"402"},"request_id":"..."}`

---

## 3. 声音克隆（两步）

### 3.1 上传 POST /v1/files/upload

multipart：`purpose=voice_clone` + `file=<音频>`。
样本：mp3/m4a/wav，10 秒~5 分钟，<20MB。

响应：`{"file":{"file_id":123456789,"bytes":213836,"created_at":...,"filename":"...","purpose":"voice_clone"},"base_resp":{"status_code":0,"status_msg":"success"}}`

其他 purpose：`prompt_audio`（风格音频，<8 秒）、`t2a_async_input`、`a2t_async_input`、`ocr_async_input`。

### 3.2 克隆 POST /v1/voice_clone

```json
{
  "file_id": 123456789,
  "voice_id": "my-voice-001",
  "clone_prompt": {"prompt_audio": 987654321, "prompt_text": "风格音频对应文本"},
  "text": "试听文本",
  "model": "speech-2.8-hd",
  "accuracy": 0.7,
  "need_noise_reduction": false,
  "need_volume_normalization": false,
  "aigc_watermark": false
}
```

`voice_id`：≥8 字符，不与系统音色冲突。复刻音色仅创建者可用。

响应：`{"input_sensitive":false,"demo_audio":"...","base_resp":{"status_code":0,"status_msg":"success"}}`

---

## 4. 音色设计 POST /v1/voice_design

```json
{
  "prompt": "讲述悬疑故事的播音员，声音低沉富有磁性，语速时快时慢。",
  "preview_text": "夜深了，古屋里只有他一人...（1-500 字符）",
  "voice_id": "可选自定义ID",
  "aigc_watermark": false
}
```

响应：`{"trial_audio":"<hex编码音频>","voice_id":"ttv-voice-2025...","base_resp":{"status_code":0,"status_msg":"success"}}`

prompt 不要写真实姓名/艺人姓名，会被风控拦截。

---

## 5. 音色列表 POST /v1/get_voice（免费）

```json
{"voice_type": "all"}
```

`voice_type`：system / voice_cloning / voice_generation / all。

响应：
```json
{
  "system_voice": [{"voice_id":"male-qn-qingse","voice_name":"青涩青年音色","description":[],"created_time":"1970-01-01"}],
  "voice_cloning": [...],
  "voice_generation": [...],
  "base_resp": {"status_code":0,"status_msg":"success"}
}
```

空 `{}` 会报 `2013 invalid params`，必须传 `voice_type`。

---

## 6. 常用系统音色

| voice_id | 名称 |
|---|---|
| male-qn-qingse | 青涩青年音色 |
| male-qn-jingying | 精英青年音色 |
| male-qn-badao | 霸道青年音色 |
| male-qn-daxuesheng | 青年大学生音色 |
| female-shaonv | 少女音色 |
| female-yujie | 御姐音色 |
| female-chengshu | 成熟女性音色 |
| female-tianmei | 甜美女性音色 |
| presenter_male / presenter_female | 主持男声/女声 |
| audiobook_male_1 / audiobook_female_1 | 有声书男声/女声 |

完整 100+ 音色用 `voices` 命令在线拉取，或用 `language_boost` 切换多语种音色。

---

## 错误码

| 场景 | 表现 |
|---|---|
| TTS/设计/克隆余额不足 | `base_resp.status_code=1008`，HTTP 200 |
| ASR 余额不足 | HTTP 402，`error.type=insufficient_balance_error` |
| 参数错误 | `base_resp.status_code=2013 invalid params` |
| 套餐不支持该能力 | `base_resp.status_code=2061 your current token plan not support model, <能力>`（token plan Key 常不支持 voice_clone / voice_design，需换按次计费 Key） |
| 鉴权失败 | HTTP 401 / `2049 invalid api key` |
| ASR 音频 >500 秒 | HTTP 400 bad_request_error |
| ASR 请求 >50MB | HTTP 413 |
| 内容敏感 | HTTP 422 |

## 参考文档

- STT 指南：https://platform.minimax.cn/docs/guides/speech-to-text
- 同步 TTS：https://platform.minimax.cn/docs/api-reference/speech-t2a-http
- 声音克隆：https://platform.minimax.cn/docs/guides/speech-voice-clone
- 音色设计：https://platform.minimax.cn/docs/api-reference/voice-design-design
- 音色列表：https://platform.minimax.cn/docs/api-reference/voice-management-get
- 文件上传：https://platform.minimax.cn/docs/guides/speech-voice-clone
