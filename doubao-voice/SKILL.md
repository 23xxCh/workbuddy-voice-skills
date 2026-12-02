---
name: doubao-voice
description: 调用火山引擎「豆包语音」全系列能力的统一工具。涵盖语音合成 TTS 3.0、音色库、声音复刻、音色设计、音色查询、语音识别 ASR、机器翻译、语音播客、同声传译、实时语音。当用户要求"用豆包语音合成/生成语音、换音色、复刻声音、设计音色、语音转文字、翻译、生成播客、同传"等任务时使用。基于新版控制台 X-Api-Key 鉴权，零第三方依赖。
agent_created: true
---

# 豆包语音（火山引擎）统一工具

## 概述

通过一个零依赖的 Python CLI（`scripts/doubao_voice.py`）调用豆包语音的全部能力，对应控制台左侧菜单的 10 个功能中心。使用新版控制台 API Key（`X-Api-Key`，形如 UUID）。

## 快速开始

脚本路径：`scripts/doubao_voice.py`（Python 3，仅标准库，无需 pip install）。

API Key 按以下优先级解析：
1. 参数 `--api-key`
2. 环境变量 `DOUBAO_VOICE_API_KEY`
3. `scripts/config.json` 中的 `{"api_key": "..."}`（当前已预置）

```bash
python scripts/doubao_voice.py tts --text "你好，世界" --output hello.mp3
python scripts/doubao_voice.py voices --search 团子
```

## 能力路由表

根据用户意图选择子命令：

| 用户想做的事 | 子命令 | 状态（2026-12-02 实测） |
|---|---|---|
| 文字转语音、朗读、配音、换音色 | `tts` | ✅ 跑通，出了 mp3 |
| 有哪些音色、找某个音色 ID | `voices` | ✅ 本地清单 |
| 音频转文字、录音转写、字幕 | `asr` | ✅ 提交接口通 |
| 文本翻译 | `translate` | ✅ 跑通，翻译成功 |
| 生成双人播客、网页/话题转播客 | `podcast` | ✅ 跑通，出了 mp3 + 对话文本 |
| 实时同声传译 | `interpreter` | ✅ WebSocket 握手通 |
| 实时语音 TTS 双向流 | `realtime` | ✅ 跑通，出了 mp3 |
| 上传样本复刻自己的声音 | `voice-clone` | ✅ 跑通，已注册复刻音色（后付费） |
| 查音色训练状态、剩余复刻次数、试听 | `voice-query` | ✅ 跑通，HTTP 200 |
| 用文字/图片描述造一个音色 | `voice-design` | ⚠️ 需预付费 S_ 音色，见下方说明 |

复刻/设计/查询三项依赖资源 **`volc.megatts.timbre`**（音色服务/音色槽位）。2026-12-02 已在控制台
开通「音色槽位（后付费）」，voice-clone / voice-query 随即实测通过（HTTP 200，成功注册复刻音色）。
排查要点（换账号/换项目时）：
1. 控制台 → 开通管理 → 开通「声音复刻模型 2.0」后，**必须再单独开通「音色服务/音色槽位」**
   （后付费 138 元/音色，首次正式合成时扣费；或购买预付费槽位 300 元/月）。只开模型不够。
2. **API Key 按项目隔离**：确认开通的项目与 Key 所属项目一致（默认 default）。
3. 后付费音色：`--custom-name` 传自定义名，脚本自动用 `speaker_id=custom_speaker_id` 格式；
   预付费音色：`--speaker-id S_xxx` 传账号音色库里真实存在的 ID。瞎编 ID 报 `resource ID is mismatched`。

⚠️ **音色设计（voice-design）特殊限制**：官方文档规定 speaker_id 必须是**账号下已购买的
S_ 开头预付费音色 ID**，且该音色仍有可设计次数。后付费音色槽位**不适用**——传后付费音色报
`55000000 resource ID is mismatched`，传 `custom_speaker_id` 格式报 `45000000 custom speaker id is empty`。
即：只有后付费槽位的账号用不了音色设计，需另购预付费音色。脚本已内置针对性诊断提示。

⚠️ **计费提醒**：后付费音色在首次用复刻音色正式合成时扣 138 元/音色并固定音色（不可再训练）；
训练试听阶段只按复刻 2.0 字符费计（约 3 元/万字符）；试听音色 7 天未正式调用会被删除。
脚本已内置 `diagnose_timbre_error()`，遇到授权错误会自动打印准确的开通指引。

其它踩坑已在脚本中修复：机器翻译 resource 已生效；播客音频在 event 361 的 data 字段（base64），
结束事件 363 含 audio_url；同传资源号是 `volc.service_type.10053`；
TTS 3.0 WebSocket 用 `X-Request-Id`（非 X-Api-Request-Id）且不需要 Resource-Id。

## 各能力用法

### 1. 语音合成 TTS 3.0（最常用）

```bash
# 基础合成（默认团子 3.0 音色）
python scripts/doubao_voice.py tts --text "要朗读的文字" --output out.mp3

# 指定音色、情绪指令、字幕
python scripts/doubao_voice.py tts --text "今天真开心" \
  --voice multi_female_wenroushunv_v3_uranus_bigtts \
  --instructions 开心 活泼 --subtitle --output out.mp3

# 调节语速/音量/音高
python scripts/doubao_voice.py tts --text "慢一点" --speed 0.8 --pitch -2 --output out.mp3
```

关键参数：
- `--voice` 音色 ID，用 `voices --search` 查；3.0 音色以 `_v3_uranus_bigtts` 结尾。
- `--model` 默认 `doubao-seed-tts-3.0`。
- `--language` 默认 `auto`。**不要传 `zh-CN`**，部分区域会报 `Unsupported language_code`。
- `--instructions` 可传自然语言表达指令，如 `温柔自然`、`开心`。
- `--subtitle` 开启字词级时间戳，另存 `.subtitle.json`。
- `--format` mp3/pcm/ogg_opus；`--sample-rate` 默认 24000。

### 2. 音色库

```bash
python scripts/doubao_voice.py voices
python scripts/doubao_voice.py voices --search 擎苍
python scripts/doubao_voice.py voices --scene 客服 --json
```

内置 **540 个 TTS 3.0 音色**（2026-12-02 从控制台 ListSpeakers 接口实抓的默认项目全量），
支持按名称/ID/场景/语种搜索，完整清单见 `references/voices.md`。
实测账号对全部 3.0 音色均可正常合成（抽样 42/42 通过），含小何、小天、云舟、团子、擎苍等。
注意：换账号/换项目时可用音色可能不同，以实际调用为准。

### 3. 语音识别（录音文件转写，异步两阶段）

```bash
# 提交并自动轮询（音频需是可下载的公网 URL）
python scripts/doubao_voice.py asr --url "https://xxx/a.mp3" --poll --output result.json

# 手动查询
python scripts/doubao_voice.py asr --query <任务ID>
```

流程：`submit` 拿任务 ID → `query` 轮询（code=1000 完成）。
模型 `--model 2.0`（volc.seedasr.auc，推荐）或 `1.0`。
本地文件需先上传到可访问 URL 或 TOS 后再提交。

### 4. 机器翻译

```bash
python scripts/doubao_voice.py translate --text "你好" "再见" "谢谢" --target en
python scripts/doubao_voice.py translate --file lines.txt --source zh --target ja
```

多条文本用空格分隔跟在 `--text` 后（不要重复写 `--text`，只有最后一条生效）。
语言用 ISO 639-1 代码（zh/en/ja/ko/fr...）。资源 `volc.speech.mt`（已实测可用）。

### 5. 语音播客

```bash
# 话题联网生成（action=4，需联网，较慢）
python scripts/doubao_voice.py podcast --topic "人工智能" --output podcast.mp3

# 长文本总结生成（action=0）
python scripts/doubao_voice.py podcast --action 0 --text "长篇原文..." --output podcast.mp3

# 已有对话文本直接合成（action=3，最快，实测推荐）
python scripts/doubao_voice.py podcast --action 3 --dialogues dialogues.json --output podcast.mp3
# dialogues.json 格式：[{"speaker":"zh_male_dayixiansheng_v2_saturn_bigtts","text":"你好"},...]
```

SSE 流式返回：脚本把 `event:361` 的 base64 音频分片拼成 mp3，`event:363` 提取 24h 下载链接，
同时另存 `.txt` 对话文本。默认 mp3/24k，关开头音效加 `--no-music`。资源 `volc.service_type.10050`。

### 6. 声音复刻 / 7. 音色设计 / 8. 音色查询

```bash
# 复刻 A：后付费音色（推荐，只需 --custom-name，脚本自动用 custom_speaker_id 格式）
python scripts/doubao_voice.py voice-clone --custom-name myclone01 \
  --audio sample.wav --demo-text "这是试听文本"

# 复刻 B：预付费音色（传账号音色库里真实存在的 S_ ID）
python scripts/doubao_voice.py voice-clone --speaker-id S_myvoice \
  --audio sample.wav --demo-text "这是试听文本"

# 音色设计：仅支持 S_ 开头预付费音色（后付费音色用不了）
python scripts/doubao_voice.py voice-design --speaker-id S_design \
  --text "试听文本" --prompt "年轻女性，声音甜美"

# 音色查询：后付费用 --name，预付费用 --speaker-id
python scripts/doubao_voice.py voice-query --name myclone01
python scripts/doubao_voice.py voice-query --speaker-id S_myvoice
```

复刻首次用该音色正式合成即"转正"并扣 138 元/音色、音色固定不可再训练，务必先试听满意再正式使用。

### 9. 同声传译

```bash
python scripts/doubao_voice.py interpreter
```

WSS 握手自检，验证账号是否具备同传接入条件（资源号 `volc.service_type.10053`）。
正式通信是二进制协议（4 字节头 + protobuf），需官方 `protos` + `ast_python_client.zip`。

### 10. 实时语音（TTS 3.0 双向流）

```bash
python scripts/doubao_voice.py realtime --text "你好，这是实时语音" --output realtime.mp3
python scripts/doubao_voice.py realtime --voice multi_male_qingcang_v3_uranus_bigtts --text "您好"
```

脚本走完整流程：WSS 连 `.../text-to-speech/{voice_id}/streaming-input` → 发 init/text/close →
收 audio 事件拼成 mp3。注意该接口用 `X-Request-Id`，**不需要** Resource-Id。
如需 ASR+LLM+TTS 的完整语音对话，参考 `agentkit-samples/realtime_voice`。

## 踩坑清单（重要）

1. **音色不匹配** `resource ID is mismatched with speaker related resource`
   —— 音色未开通，或音色版本与接口不匹配（3.0 接口只认 3.0 音色，2.0/1.0 音色不能用）。
2. **language_code 报错** `Unsupported language_code "zh-CN" in this region`
   —— 省略该参数（默认 auto）即可。
3. **资源未授权** `requested resource not granted`
   —— 该 API Key 未开通对应能力，去控制台开通/购买。
4. **复刻音色命名** `S_`/`ICL_` 等前缀为系统保留；自定义音色 8~256 字符、字母开头。
5. **鉴权体系区分**：新版控制台只需 `X-Api-Key`；旧版控制台用 `X-Api-App-Key + X-Api-Access-Key`。本工具统一用新版。

## 资源

### scripts/
- `doubao_voice.py`：统一 CLI，全部能力的实现。
- `config.json`：API Key 配置（注意保密，不要外传）。

### references/
- `api.md`：各接口 endpoint、鉴权头、参数详解、官方文档 URL。
- `voices.md`：TTS 3.0 完整音色清单。

## 官方参考

- 文档首页：https://docs.volcengine.com/docs/doubao-voice
- TTS 3.0 HTTP 流式：https://docs.volcengine.com/docs/doubao-voice/seed-tts-3-0-http-streaming
- TTS 3.0 WebSocket：https://www.volcengine.cn/docs/doubao-voice/seed-tts-3-0-websocket
- 音色列表：https://docs.volcengine.com/docs/doubao-voice/voice-list-3-0-1
- 声音复刻：https://www.volcengine.com/docs/doubao-voice/tone-training-http
- 音色设计：https://www.volcengine.cn/docs/doubao-voice/seed-tts-3-0-voice-design-api
- 录音文件识别：https://volcengine.com/docs/6561/2606791
- 机器翻译：http://docs.volcengine.com/docs/6561/2306735
- 同声传译：https://docs.volcengine.com/docs/doubao-voice/simultaneous-interpretation
- 语音播客：https://www.volcengine.com/docs/DoubaoVoice/podcast
