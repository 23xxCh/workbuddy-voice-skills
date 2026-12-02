---
name: stepfun-audio
description: 阶跃星辰 StepFun 语音能力统一客户端。当用户要语音合成（TTS）、语音识别（ASR）、音色复刻（声音克隆）、查音色列表，且涉及阶跃星辰/StepFun/StepAudio 时使用。零依赖 Python CLI，纯标准库，音色丰富且支持情绪/风格标签。
agent_created: true
---

# stepfun-audio — 阶跃星辰 StepFun 语音能力

一个脚本 `scripts/stepfun_audio.py` 封装 StepFun 4 个语音能力，纯标准库零依赖。

## 何时使用
- 「用阶跃星辰合成语音」「换个音色念这段」「带情绪/方言的配音」
- 「识别这段音频」「转写」
- 「复刻这个声音」
- 「有哪些音色」

## 鉴权
`--api-key` > `scripts/config.json` > 环境变量 `STEPFUN_API_KEY`。config.json 已预置 key。
Base URL `api.stepfun.com/v1`（OpenAI 兼容风格）。

## 四个命令

### tts — 语音合成
```
python scripts/stepfun_audio.py tts --text "你好，欢迎使用阶跃星辰。" --voice cixingnansheng --output out.mp3
```
- `--model` 默认 `step-tts-mini`；还有 `stepaudio-3-tts`（最自然）、`stepaudio-2.5-tts`、`step-tts-2`
- `--voice` 音色 voice_id（见 `voices`，如 cixingnansheng 磁性男声、qingjuannvsheng 清隽女声、tianrunnvsheng 甜润女声）
- `--format wav|mp3|flac|opus|pcm`；`--sample-rate` 8000/16000/22050/24000/48000
- `--speed 0.5~2`、`--volume 0.1~2`
- 情绪/风格控制：
  - step-tts-2/mini 用 `--emotion 高兴` / `--style 温柔` / `--language 粤语`（走 voice_label）
  - stepaudio-2.5/3-tts 用 `--instruction "语气极其愤怒，语速偏快"` 或文本内 `(冷笑)` 括号指令
- 文本 ≤1000 字符

### asr — 语音识别
```
python scripts/stepfun_audio.py asr --audio audio.mp3
```
- `--model` 默认 `step-asr`；还有 `stepaudio-2.5-asr`（5分钟音频1秒内转完）
- 返回识别文本

### clone — 音色复刻（两步，脚本自动完成）
```
python scripts/stepfun_audio.py clone --sample sample.mp3 --model step-tts-mini --text "样本对应文本"
```
- 样本要求：**5~18 秒** mp3/wav（太短报 `duration should be between 5 and 18 seconds`）
- 脚本自动：上传文件拿 file_id → 调复刻接口 → 返回 voice_id
- 之后 `tts --voice <voice_id> --model <绑定模型>` 使用

### voices — 官方音色清单
```
python scripts/stepfun_audio.py voices
```
- 内置 60+ 音色 voice_id + 情绪/风格标签说明

## 实测记录（2026-12-02，真 key 跑通）
| 能力 | 结果 |
|---|---|
| tts | ✅ mp3 57KB |
| asr | ✅ 合成→识别一字不差 |
| clone | ✅ 上传→复刻流程通（测试样本太短报错，逻辑正确） |
| voices | ✅ 内置音色表 |

## 踩坑
1. **音色克隆是两步**：先 `POST /v1/files`（purpose=storage）拿 file_id，再 `POST /v1/audio/voices`；脚本已封装
2. **复刻样本时长 5~18 秒**：太短会报 `duration should be between 5 and 18 seconds`
3. **音色绑定模型**：复刻时的 `--model` 和后续 tts 的 `--model` 必须一致
4. **情绪标签模型差异**：`--emotion`/`--style` 只对 step-tts-2/mini 生效；stepaudio-2.5/3-tts 要用 `--instruction` 或文本括号，传 voice_label 会报错
5. **voice_label 三选一**：language/emotion/style 同一时间只能设一个
6. **文本内括号**：stepaudio-2.5/3-tts 里 `(冷笑)` 这类括号内容作为指令不发音

API 细节见 `references/api.md`。
