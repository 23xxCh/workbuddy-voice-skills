---
name: bailian-audio
description: 阿里云百炼语音能力统一客户端。当用户要做语音合成（TTS）、语音识别（ASR）、语音对话（S2S/Omni）、音色复刻（声音克隆）、音色设计（文字描述造音色）、查询音色列表，且涉及阿里云百炼/DashScope/通义/Qwen-Audio/CosyVoice/Qwen-Omni 时使用。零依赖 Python CLI，纯标准库实现。
agent_created: true
---

# bailian-audio — 阿里云百炼语音能力

一个脚本 `scripts/bailian_audio.py` 封装百炼 6 个语音能力，纯标准库、零第三方依赖。

## 何时使用

- 「用阿里云/百炼/通义合成一段语音」「换个音色读这段文字」
- 「识别这段音频/转写」「会议录音转文字」「说话人分离」
- 「语音对话」「让 AI 听这段话用语音回答」（S2S）
- 「克隆这个声音」「复刻音色」「用文字描述造一个音色」
- 「列出有哪些音色」

## 鉴权

API Key 读取优先级：`--api-key` 参数 > `scripts/config.json` > 环境变量 `DASHSCOPE_API_KEY` / `BAILIAN_API_KEY`。
config.json 已预置 key（显式预置优先于环境变量，避免环境里残留的其他 key 干扰）。

Endpoint 用老域名 `dashscope.aliyuncs.com`（实测可用，无需 WorkspaceId）。若账号所在地域不同，见 references/api.md 换域名。

## 六个命令

所有命令：`python scripts/bailian_audio.py <命令> [参数]`（可加 `--api-key` 覆盖）。

### 1. tts — 语音合成（文本 → 语音文件）
```
python scripts/bailian_audio.py tts --text "你好，欢迎使用百炼" --voice longanhuan_v3.1 --output out.wav
```
- 默认模型 `qwen-audio-3.1-tts-flash`，默认音色 `longanhuan_v3.1`
- `--model` 可切 `qwen-audio-3.1-tts-plus` / `qwen-audio-3.0-tts-*` / `cosyvoice-v2` 等
- `--format wav|mp3`、`--sample-rate 24000`、`--instruction "用温柔的语气慢一点"`（情感/方言控制）
- `--language-hints zh-sh`（方言，如上海话）；正文里可直接写情感标签 `[excited]...[laughing]...`
- 输出：接口返回临时音频 URL，脚本自动下载存盘

### 2. asr — 语音识别（音频 → 文字）
```
python scripts/bailian_audio.py asr --audio recording.mp3
python scripts/bailian_audio.py asr --audio recording.wav --diarize   # 说话人分离
```
- 默认模型 `qwen-audio-3.1-asr-flash`，本地文件自动转 Base64 Data URI（也支持公网 URL）
- `--diarize` 开启说话人分离（仅单声道有效）
- `--language-hints`、`--format`、`--sample-rate` 可选
- 短音频（≤5分钟）同步识别；长音频另见 references/api.md 的 filetrans 异步接口

### 3. s2s — 语音对话（Qwen-Omni，文本/音频 → 语音回复）
```
python scripts/bailian_audio.py s2s --text "用一句话跟我打个招呼。" --output reply.wav
python scripts/bailian_audio.py s2s --audio question.wav --instruction "你是温柔的客服" --output reply.wav
```
- 默认模型 `qwen3.5-omni-flash`，默认音色 `Tina`
- `--text` 和 `--audio` 至少给一个；都给就是「音频+问题」的语音对话
- 输出：SSE 流式，文本打印、音频（Base64 裸 PCM）自动补 WAV 头存盘
- 其他音色：`Cindy` `Cici` `Ryan` `Mia` `Evan` `Cherry` 等，`voices` 可查

### 4. clone — 音色复刻（音频样本 → 可复用 voice_id）
```
python scripts/bailian_audio.py clone --sample voice_sample.wav --prefix myvoice
```
- 样本要求：**≥5 秒连续清晰人声，推荐 10~20 秒**，≤10MB，WAV/MP3/M4A，≥16kHz
  - 太短会报 `Audio.AudioShortError: valid audio too short!`（实测踩坑）
- 返回 voice_id，绑定 `--model`（默认 qwen-audio-3.1-tts-flash）
- 之后用 `tts --voice <voice_id> --model <同一模型>` 复刻说话
- `--preview` 保存预览音频；`--lang` 样本语种（zh/en/ja/ko...）

### 5. design — 音色设计（文字描述 → 可复用 voice_id）
```
python scripts/bailian_audio.py design --prompt "沉稳的中年男声，低沉磁性，语速平稳" --preview-text "各位听众大家好"
```
- 无需音频样本，`--prompt` 描述声音（性别/年龄/音调/语速/情感，中英文，≤500字）
- 返回 voice_id（绑定模型）+ 预览音频
- 之后同样用 `tts --voice <voice_id> --model <绑定模型>` 合成

### 6. voices — 音色列表
```
python scripts/bailian_audio.py voices              # 内置系统音色清单
python scripts/bailian_audio.py voices --custom     # 账号下已创建的复刻/设计音色
```

## 实测记录（2026-12-02，真 key 跑通）

| 能力 | 结果 |
|---|---|
| tts | ✅ wav 24kHz |
| asr | ✅ 合成→识别一字不差 |
| s2s 文本→语音 | ✅ 出 wav（裸 PCM 已补头） |
| s2s 音频→语音 | ✅ 听音频用语音回复 |
| clone | ✅ 长样本（>5s）成功；短样本报错（已写进坑） |
| design | ✅ 返回 voice_id + 预览 wav |
| voices --custom | ✅ 列出账号音色含 status |

## 踩坑清单

1. **Base URL**：用 `dashscope.aliyuncs.com`，实测 `sk-` 这把 key 通；新域名 `{WorkspaceId}.cn-beijing.maas.aliyuncs.com` 需业务空间 ID，本 skill 用老域名免配
2. **CosyVoice 经典接口** `/api/v1/services/aigc/text2audio/synthesis` 会报 `url error`，改用 Qwen-Audio-TTS 的 `SpeechSynthesizer` 接口
3. **TTS/ASR/S2S 端点不同**：TTS 是 `audio/tts/SpeechSynthesizer`，ASR 是 `aigc/multimodal-generation/generation`，S2S 是 OpenAI 兼容 `compatible-mode/v1/chat/completions`
4. **音色不能跨模型**：系统音色、复刻音色、设计音色都绑定具体模型，`tts` 的 `--model` 必须和音色所属模型一致，否则 `InvalidParameter`
5. **Omni 音色区分**：`Tina`/`Cindy` 等属 Qwen3.5/3.8-Omni；`Cherry`/`Nofish` 等属 Qwen3-Omni。`qwen3.5-omni-flash` 传 `Cherry` 会报不支持
6. **S2S 必须流式**：Omni 语音输出必须 `stream=true`，输出是 Base64 裸 PCM(int16)，脚本已自动补 WAV 头
7. **音色复刻样本时长**：<5 秒会失败，务必用 10~20 秒清晰朗读
8. **livetranslate 模型**需 `translation_options` 参数，本 skill 的 s2s 用 qwen3.5-omni-flash 路线，不涉及

更多参数与 API 细节见 `references/api.md`。
