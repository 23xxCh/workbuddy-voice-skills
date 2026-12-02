---
name: mimo-audio
description: 调用小米 MiMo 音频全系列能力的统一工具。涵盖语音合成 TTS 2.5（预置音色）、语音识别 ASR、音色克隆（音频样本复刻任意声音）、音色设计（文字描述生成音色）。当用户要求"用小米 MiMo 合成语音、语音转文字、克隆声音、复刻音色、设计音色、小米 TTS/ASR"等任务时使用。OpenAI 兼容接口，基于 Bearer Token 鉴权，零第三方依赖。
agent_created: true
---

# 小米 MiMo 音频统一工具

## 概述

通过一个零依赖的 Python CLI（`scripts/mimo_audio.py`）调用小米 MiMo 的 4 项音频能力。接口是 OpenAI Chat Completions 兼容格式，走 `https://token-plan-cn.xiaomimimo.com/v1`，Bearer Token 鉴权，仅用 Python 标准库（无需 pip install）。

## 快速开始

脚本路径：`scripts/mimo_audio.py`（Python 3，仅标准库）。

Token 按以下优先级解析（**config.json 优先于环境变量**，避免环境中残留的其它 key 干扰）：
1. 参数 `--api-key`
2. `scripts/config.json` 中的 `{"api_key": "..."}`（当前已预置）
3. 环境变量 `MIMO_API_KEY`

```bash
python scripts/mimo_audio.py tts --text "你好，世界" --output hello.wav
python scripts/mimo_audio.py voices
```

## 能力路由表

| 用户想做的事 | 子命令 | 状态（2026-12-02 实测） |
|---|---|---|
| 文字转语音、朗读、配音、换预置音色 | `tts` | ✅ 出 wav |
| 音频转文字、录音转写、字幕 | `asr` | ✅ 识别准确 |
| 上传样本复刻任意声音 | `clone` | ✅ 出 wav |
| 用文字描述生成一个新音色 | `design` | ✅ 出 wav |
| 有哪些预置音色 | `voices` | ✅ 本地清单 |

## 用法

### 1. 语音合成（预置音色）

```bash
python scripts/mimo_audio.py tts --text "要合成的文字" --voice 冰糖 --output out.wav
```

- 音色用 `--voice` 指定，见 `voices`（默认 `mimo_default`，中国集群=冰糖）。
- 风格控制用 `--style "温柔甜美地"`，或在文本里嵌风格标签，如 `(撒娇)起床啦~`、
  `(东北话)哎呀妈呀`、`(唱歌)歌词`。支持情绪、方言、角色扮演、唱歌等。
- 目标文本放在 assistant 消息，风格指令放 user 消息（脚本已处理）。

### 2. 语音识别

```bash
python scripts/mimo_audio.py asr --audio speech.wav --lang zh --output text.txt
```

- 仅支持 wav / mp3，Base64 后 ≤10MB。
- `--lang` 取 `auto` / `zh` / `en`，默认 auto；明确语种可提升准确率。
- 原生支持粤语、吴语、闽南语、四川话等方言。

### 3. 音色克隆（用音频样本复刻声音）

```bash
python scripts/mimo_audio.py clone --sample reference.mp3 \
  --text "用克隆的声音说这句话" --output clone.wav
```

- `--sample` 是参考音色样本（wav/mp3，Base64 后 ≤10MB），通常 3~10 秒清晰人声效果最佳。
- 每次调用直接带样本合成，**无需预先注册音色**（与豆包语音的复刻流程不同）。
- 可加 `--style` 控制说这句话的语气。

### 4. 音色设计（文字描述生成音色）

```bash
python scripts/mimo_audio.py design \
  --prompt "一位年迈的老先生，带北方口音的普通话，语速缓慢沉稳，嗓音略带沙哑沧桑" \
  --text "孩子，慢点走，天黑路滑。" --output design.wav
```

- `--prompt` 描述音色（性别/年龄/质感/语气/人设/场景），中英文均可，1~4 句为佳。
- `--text` 是朗读文字；不传则配 `--optimize` 让模型智能润色预览文本。
- 描述要具体，避免矛盾特征与"混响/回声/EQ"等后期词。

## 预置音色

| Voice ID | 说明 | 语种 |
|---|---|---|
| mimo_default | 默认（中国集群=冰糖） | 中文 |
| 冰糖 / 茉莉 / 苏打 / 白桦 | 精品音色 | 中文 |
| Mia / Chloe / Milo / Dean | 精品音色 | 英文 |

## 踩坑提示

- **Base URL 必须用 `token-plan-cn.xiaomimimo.com/v1`**：官方文档示例的 `api.xiaomimimo.com/v1` 用此 Token 会 401。
- **鉴权是 Bearer Token**：`Authorization: Bearer <token>`，不是 X-Api-Key。
- **TTS 目标文本必须在 assistant 角色**：放 user 里不出声（脚本已处理）。
- **音色克隆/设计的流式接口是兼容模式**：仅推理完成后一次性返回，非真流式；本脚本用非流式，直接拿完整 wav。
- **输出格式**：非流式返回 base64 编码的 WAV（24kHz/16bit/mono），脚本解码即存。
- **计费**：TTS/ASR 按量计费，音色克隆/设计限时免费（以控制台账单为准）。

## 资源

- `scripts/mimo_audio.py`：统一 CLI，全部逻辑。
- `references/api.md`：各接口详细参数、模型说明、官方 URL、风格标签全集。
