# 阿里云百炼语音 API 参考（bailian-audio）

整理自百炼官方文档，2026-12-02 实测。所有 endpoint 基于华北2（北京）老域名 `https://dashscope.aliyuncs.com`，鉴权 `Authorization: Bearer <API-Key>`。

## 地域与域名

| 地域 | 老域名（本 skill 用） | 新域名（需 WorkspaceId） |
|---|---|---|
| 华北2（北京） | `dashscope.aliyuncs.com` | `{WorkspaceId}.cn-beijing.maas.aliyuncs.com` |
| 新加坡 | `dashscope-intl.aliyuncs.com` | `{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com` |

老域名实测可用，无需业务空间 ID。

---

## 1. TTS 语音合成

`POST /api/v1/services/audio/tts/SpeechSynthesizer`

```json
{
  "model": "qwen-audio-3.1-tts-flash",
  "input": {
    "text": "你好，欢迎使用阿里云百炼。",
    "voice": "longanhuan_v3.1",
    "format": "wav",
    "sample_rate": 24000,
    "instruction": "用温柔的语气慢一点",
    "language_hints": ["zh-sh"]
  }
}
```

响应：`output.audio.url`（临时 URL，需再 GET 下载）、`output.audio.data`（部分情况）、`usage.characters`。

模型：
- Qwen-Audio-TTS（推荐）：`qwen-audio-3.1-tts-flash`、`qwen-audio-3.1-tts-plus`、`qwen-audio-3.0-tts-flash`、`qwen-audio-3.0-tts-plus`
- CosyVoice：`cosyvoice-v3.5-plus`、`cosyvoice-v3.5-flash`、`cosyvoice-v3-plus`、`cosyvoice-v3-flash`、`cosyvoice-v2`
- Qwen3-TTS：`qwen3-tts-flash`
- MiniMax：`MiniMax/speech-2.8-hd` 等

系统音色（voice 值）：
- 3.1 系列：`longanhuan_v3.1`、`longanlingxin_v3.1`、`longanfengyue_v3.1`、`xunanchuan_v3.1`
- 3.0 系列：`longanlingxin`、`longanlufeng`、`longanfengyue`、`longanyuanfei`、`longanlingxi`、`longanxiaoxin`、`longjielidou_v3.6`、`longpaopao_v3.6`、`longhuohuo_v3.6`、`longchuanshu_v3.6`、`loongmary`、`loongeva_v3.6`、`loongjohn`
- 情感标签写入 text：`[excited]` `[sad]` `[angry]` `[laughing]` `[whispers]` `[asmr]` 等
- 方言：`language_hints: ["zh-sh"]`（上海话），或用 `instruction: "请讲上海话。"`

注意：CosyVoice 经典接口 `/api/v1/services/aigc/text2audio/synthesis` 会报 `url error`，用上面的 SpeechSynthesizer 接口。

---

## 2. ASR 语音识别

`POST /api/v1/services/aigc/multimodal-generation/generation`，header 加 `X-DashScope-SSE: disable`

```json
{
  "model": "qwen-audio-3.1-asr-flash",
  "input": {
    "messages": [{
      "role": "user",
      "content": [{
        "type": "input_audio",
        "input_audio": {
          "data": "https://example.com/audio.wav"
        }
      }]
    }]
  },
  "parameters": {
    "format": "wav",
    "sample_rate": "16000",
    "language_hints": ["zh"],
    "speaker_diarization_enabled": true,
    "keep_dialect": false
  }
}
```

- 音频 `data` 支持公网 URL 或 `data:audio/wav;base64,...`
- 响应：同步识别 `output.text`（累计完整文本）、`output.sentence`（句级详情）、`output.sentences[].speaker_id`（说话人分离时）
- 模型：`qwen-audio-3.1-asr-flash`（≤5分钟同步）、`qwen-audio-3.1-asr-flash-filetrans`（≤12小时异步）、`qwen3-asr-flash`、`fun-asr`、`paraformer-v2`
- 长音频 filetrans：提交任务返回 task_id，查询结果文件 `transcripts[].text`

---

## 3. S2S 语音对话（Qwen-Omni，文件模式）

`POST /compatible-mode/v1/chat/completions`（OpenAI 兼容）

```json
{
  "model": "qwen3.5-omni-flash",
  "messages": [{
    "role": "user",
    "content": [
      {"type": "input_audio", "input_audio": {"data": "data:audio/wav;base64,...", "format": "wav"}},
      {"type": "text", "text": "请听这段话，然后用语音简短回复我。"}
    ]
  }],
  "modalities": ["text", "audio"],
  "audio": {"voice": "Tina", "format": "wav"},
  "stream": true
}
```

- **必须 `stream=true`**，SSE 流中 `choices[0].delta.content` 是文本，`choices[0].delta.audio.data` 是 Base64 音频分片
- 音频是**裸 PCM int16**（采样率 24000），不是 WAV，需补 44 字节 WAV 头（脚本已处理）
- 输入音频 Base64 < 10MB，支持 WAV/MP3/M4A 等
- Omni 音色：
  - Qwen3.5/3.8-Omni：`Tina`(甜甜)、`Cindy`(台湾)、`Cici`(绵绵)、`Ryan`(甜茶)、`Mia`(舒然)、`Evan`(江晨)、`Theo Calm`、`Serena`、`Maia`、`Momo`、`Joyner` 等（+ 方言音色 `Rocky` 粤语/`Sunny` 四川话/`Dylan` 北京话/`Peter` 天津话）
  - Qwen3-Omni：`Cherry`(芊悦)、`Nofish`、`Jada`(上海话)、`Roy`(闽南语)
- 模型：`qwen3.5-omni-flash`、`qwen3.5-omni-plus`、`qwen3-omni-flash`、`qwen3.8-omni-flash-realtime`
- 实时语音对话另有 Realtime API（WebSocket/WebRTC/AOQ），本 skill 用文件模式（HTTP，零依赖）

---

## 4. 音色复刻 / 音色设计

`POST /api/v1/services/audio/tts/customization`，model 固定 `voice-enrollment`

### 创建复刻音色
```json
{
  "model": "voice-enrollment",
  "input": {
    "action": "create_voice",
    "target_model": "qwen-audio-3.1-tts-flash",
    "prefix": "myvoice",
    "audio": "data:audio/wav;base64,...",
    "language_hints": ["zh"],
    "max_prompt_audio_length": 10.0,
    "enable_preprocess": false
  }
}
```

### 创建设计音色
```json
{
  "model": "voice-enrollment",
  "input": {
    "action": "create_voice",
    "target_model": "qwen-audio-3.1-tts-flash",
    "prefix": "design",
    "voice_prompt": "沉稳的中年男性播音员，音色低沉浑厚，富有磁性，语速平稳",
    "preview_text": "各位听众朋友，大家好，欢迎收听晚间新闻。",
    "language_hints": ["zh"]
  }
}
```

两者响应：`output.voice_id`、`output.preview_audio.data`（Base64 预览音频）。

### 音色管理
```json
{"model": "voice-enrollment", "input": {"action": "list_voice", "page_size": 20}}
{"model": "voice-enrollment", "input": {"action": "query_voice", "voice_id": "..."}}
{"model": "voice-enrollment", "input": {"action": "delete_voice", "voice_id": "..."}}
```
- 列表响应：`output.voice_list[]`（`voice_id`、`target_model`、`status`）、`output.total_count`
- 状态：`DEPLOYING`（审核中）、`OK`（可用）、`UNDEPLOYED`（不可用）
- 复刻样本要求：WAV(16-bit)/MP3/M4A，10~20秒推荐（最少5秒连续清晰人声），≤10MB，≥16kHz
- `voice_prompt` ≤500字（中英文），`preview_text` 15~200字
- 音色绑定 `target_model`，合成时必须同一模型，不可跨模型
- 自定义音色总数上限 1000（复刻+设计共用）

---

## 官方文档索引

- ASR 概述：https://docs.bailian.console.aliyun.com/zh/model-studio/asr-model
- TTS 概述：https://docs.bailian.console.aliyun.com/zh/model-studio/tts-model
- S2S 概述：https://docs.bailian.console.aliyun.com/zh/model-studio/s2s-model
- 非实时 ASR：https://docs.bailian.console.aliyun.com/zh/model-studio/non-realtime-speech-recognition-user-guide
- 非实时 TTS：https://docs.bailian.console.aliyun.com/zh/model-studio/non-realtime-tts-user-guide
- Qwen-Omni：https://docs.bailian.console.aliyun.com/zh/model-studio/qwen-omni
- Omni 音色列表：https://docs.bailian.console.aliyun.com/zh/model-studio/omni-voice-list
- 音色复刻 HTTP API：https://docs.bailian.console.aliyun.com/zh/model-studio/voice-clone-design-http-api
- 音色设计：https://docs.bailian.console.aliyun.com/zh/model-studio/voice-design-user-guide
