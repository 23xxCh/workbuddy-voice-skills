---
name: moss-audio
description: 调用模思 MOSS 平台音频全系列能力的统一工具。涵盖单人语音合成 TTS（moss-tts）、音色库查询、音色克隆（上传音频样本创建可复用音色）、音色设计（文字描述生成语音/音色）、音频转写 ASR（含说话人分离）、多人对话语音合成 TTSD。当用户要求"用模思/MOSS 合成语音、转写音频、克隆音色、设计音色、生成多人播客对话"等任务时使用。OpenAI 兼容接口，Bearer Token 鉴权，零第三方依赖。
agent_created: true
---

# 模思 MOSS 音频统一工具

## 概述

通过一个零依赖的 Python CLI（`scripts/moss_audio.py`）调用模思 MOSS 的 6 项音频能力。接口 OpenAI 兼容，base URL `https://api.mosi.cn`，Bearer Token 鉴权，仅用 Python 标准库（无需 pip install）。

## 快速开始

脚本路径：`scripts/moss_audio.py`（Python 3，仅标准库）。

Token 按以下优先级解析（config.json 优先于环境变量）：
1. 参数 `--api-key`
2. `scripts/config.json` 中的 `{"api_key": "..."}`（当前已预置）
3. 环境变量 `MOSS_API_KEY`

```bash
python scripts/moss_audio.py voices --limit 20
python scripts/moss_audio.py tts --text "你好" --voice-id <ID> --output out.mp3
```

## 能力路由表

| 用户想做的事 | 子命令 | 状态（2026-12-02 实测） |
|---|---|---|
| 文字转语音、朗读、配音（指定音色） | `tts` | ✅ 出 mp3 |
| 有哪些音色、找 voice_id | `voices` | ✅ 接口通 |
| 上传样本复刻声音、创建可复用音色 | `clone` | ✅ 返回 voice_id |
| 用文字描述生成音色/语音 | `design` | ✅ 出 mp3 |
| 音频转文字、会议转写、说话人分离 | `asr` | ✅ 识别准确 |
| 双人对话、播客、访谈语音 | `dialogue` | ✅ 出 mp3 |

## 用法

### 1. 音色库

```bash
python scripts/moss_audio.py voices --limit 100
```
每行是 `voice_id` + 名称。TTS 必须传真实 voice_id（账号音色库里的）。

### 2. 单人语音合成 TTS

```bash
python scripts/moss_audio.py tts --text "要合成的文字" \
  --voice-id 4fd0157a-... --output out.mp3
```
- 模型默认 `moss-tts-2.0-flash-preview`（也可用 `--model` 换 1.5-flash / 1.0-pro）
- flash 系列支持文本里插停顿 `[pause 0.8s]`，支持 `--language Chinese/English` 指定发音语种（全称，不是 zh/en）
- 默认直接返回音频二进制；输出格式用 `--format` 选（mp3/wav/...）

### 3. 音色克隆（创建可复用音色）

```bash
python scripts/moss_audio.py clone --sample reference.wav --name "我的音色"
```
- 上传参考音频（wav/mp3/m4a/flac，≤10MB，≤30 秒）
- 返回 `voice_id`，之后 `tts --voice-id <新ID>` 就能用这个克隆音色
- 与小米 MiMo 的"每次带样本合成"不同，模思是**先创建音色、再复用**

### 4. 音色设计（文字描述生成）

```bash
python scripts/moss_audio.py design \
  --text "欢迎收听今晚的节目" \
  --instruction "一位温柔自然、略带微笑感的年轻女声" \
  --output design.mp3
```
- `--instruction` 描述声音（风格/年龄/情绪/语速/人设）
- 加 `--create-voice` 可同时创建可复用音色（返回 voice_id，需 delivery_method=url）

### 5. 音频转写 ASR

```bash
python scripts/moss_audio.py asr --audio meeting.mp3            # 完整文本
python scripts/moss_audio.py asr --audio meeting.mp3 --diarize  # 说话人分离
```
- 支持 14 种音视频格式（mp3/wav/m4a/mp4/webm...），单文件 ≤512MB，最长 60 分钟
- `--diarize` 开启多说话人分离（输出含说话人和时间戳）
- 默认 JSON，取 `text` 字段；`--response-format` 可切 text/verbose_json

### 6. 多人对话语音合成 TTSD

```bash
# 方式一：两段台词
python scripts/moss_audio.py dialogue \
  --voice-a <ID_A> --voice-b <ID_B> \
  --text-a "你好，今天怎么样？" --text-b "挺好的，谢谢！" \
  --output dialogue.mp3

# 方式二：JSON 文件（多段对话）
python scripts/moss_audio.py dialogue \
  --voice-a <ID_A> --voice-b <ID_B> \
  --segments dialogue.json --output dialogue.mp3
```
- segments JSON 格式：`[{"speaker":"a","text":"..."},{"speaker":"b","text":"..."}]`
- `--voice-a` / `--voice-b` 务必用**不同** voice_id（相同音色对话效果差）
- 台词太短可能产出近似空音频，给足内容

## 踩坑提示

- **Base URL 是 `api.mosi.cn`**：文档站的 `https://platform.moss.cn` 是控制台/文档，API 走 `api.mosi.cn`。
- **TTS 只认 voice_id**：不接受 voice_url / voice_data / 内联音频 / base64，必须先用 `voices` 或 `clone` 拿 ID。
- **language 用全称**：`Chinese`、`English`，不是 `zh`/`en`（且仅 flash 系列支持）。
- **TTSD 需要 Platform 头**：脚本已自动加 `Platform: moss-platform`。
- **转写输入源四选一**：`file`（本地，脚本用这个）/ `file_id` / `url` / `audio_url`，不支持 base64 内联。
- 计费：按量人民币/积分，详见 references/api.md。

## 资源

- `scripts/moss_audio.py`：统一 CLI，全部逻辑。
- `references/api.md`：各接口详细参数、模型清单、官方 URL。
