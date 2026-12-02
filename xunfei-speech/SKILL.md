---
name: xunfei-speech
description: 调用科大讯飞语音能力的统一工具。涵盖在线语音合成 TTS（流式版，xiaoyan 等发音人、mp3/pcm/opus 多格式、语速/音量/音高可调、多语种）和语音听写 ASR（流式版，中文普通话/英文/方言、动态修正、标点、最长 60s）。当用户要语音合成、配音、语音转文字、中文转写、会议纪要、讯飞 TTS/ASR 时使用。HMAC-SHA256 签名鉴权 + 手写 WebSocket 客户端，纯标准库零依赖，APPID/APIKey/APISecret 走 config.json。
agent_created: true
---

# 科大讯飞语音 Skill

一个脚本 `scripts/xunfei_speech.py` 封装讯飞 **2 个能力**，纯标准库零依赖（HMAC 签名 + 手写 WebSocket）。

## ✅ 当前 Key 实测状态（2026-12）

2 个能力全部用真实凭证实测通过：
- `tts` ✅ 中文合成正确（修复 tte=utf8 后），mp3/raw/opus 格式、语速/音量/音高参数都生效；英文合成也正常
- `asr` ✅ 中文普通话识别一字不差（「起床啦，太阳都晒到屁股了…」），英文识别正确；动态修正、直接传 PCM 都验证通过
- TTS→ASR 闭环回测：合成「你好，欢迎使用科大讯飞语音合成服务。」再识别，结果完全一致

## 何时使用

- 文字转语音、配音、中文朗读 → `tts`
- 语音转文字、会议纪要、中文/英文转写 → `asr`

## 鉴权配置

需要讯飞开放平台应用的三件套：**APPID + APIKey + APISecret**。优先级：`--config` > `scripts/config.json` > 环境变量。

`scripts/config.json`：
```json
{
  "app_id": "你的APPID",
  "api_key": "你的APIKey",
  "api_secret": "你的APISecret"
}
```

对应环境变量：`XUNFEI_APP_ID` / `XUNFEI_API_KEY` / `XUNFEI_API_SECRET`。

鉴权原理：用 APISecret 对 `host/date/request-line` 做 HMAC-SHA256 签名，签名信息 base64 后作为 URL 参数 `authorization`。签名有效窗口 5 分钟，需保证系统时间准确。

## 能力一览

| 能力 | 命令 | 计费 | 说明 |
|---|---|---|---|
| 在线语音合成 | `tts` | 按字符 | 流式版，多发音人多语种，mp3/pcm/opus，语速/音量/音高 |
| 语音听写 | `asr` | 按时长 | 流式版，中文普通话/英文/方言，动态修正，标点，≤60s |

## 用法示例

语音合成（中文，默认 xiaoyan 发音人）：
```bash
python scripts/xunfei_speech.py tts --text "你好，欢迎使用科大讯飞语音服务。" --output out.mp3
```

语音合成（调语速/音量/音高）：
```bash
python scripts/xunfei_speech.py tts --text "今天天气真好。" --voice xiaoyan --speed 60 --volume 55 --pitch 50 --output out.mp3
```

语音合成（PCM/opus 格式、8k 采样率）：
```bash
python scripts/xunfei_speech.py tts --text "测试" --format raw --output out.pcm
python scripts/xunfei_speech.py tts --text "test" --format opus --sample-rate 8000 --output out.opus
```

语音识别（中文普通话）：
```bash
python scripts/xunfei_speech.py asr --audio meeting.mp3 --language zh_cn --output result.txt
```

语音识别（英文 + 动态修正 + 实时打印）：
```bash
python scripts/xunfei_speech.py asr --audio call.wav --language en_us --stream
python scripts/xunfei_speech.py asr --audio meeting.wav --dynamic --stream
```

## 关键参数

- **发音人 voice**：`xiaoyan`（默认，已验证可用）；更多如 `xiaoyuan`、`x4_*`、`x2_JaJp_ZhongCun`（日语）、`x2_KoKr_Miya`（韩语）、`x3_xiaoyue`（粤语）等需在控制台单独开通，未开通报 `11200 licc failed`
- **TTS 格式 format**：mp3（aue=lame，需 sfl=1）/ raw（裸 PCM）/ opus / opus-wb
- **TTS 采样率**：`--sample-rate 16000`（默认）/ 8000
- **TTS 语速/音量/音高**：speed/volume/pitch 都是 0-100，默认 50
- **TTS 文本编码 tte**：脚本固定 `utf8`（关键，见踩坑 1）
- **ASR 语种 language**：`zh_cn`（中文普通话，默认）/ `en_us`（英文）；方言用小语种接口（脚本未开放 URL 切换）
- **ASR 方言 accent**：默认 `mandarin`；方言值需在控制台开通后获取
- **ASR 动态修正 --dynamic**：仅中文普通话支持，需控制台开通；开启后返回可能替换前文
- **ASR 标点**：默认开启（ptt=1）

## 踩坑记录（实测）

1. **TTS 必须传 `tte=utf8`，否则中文合成出乱码**：默认不传 tte 时讯飞按 GBK 解析 UTF-8 文本，合成出的语音是乱码（ASR 回测完全对不上）。脚本已固定 `tte=utf8` 并文本按 UTF-8 编码，修复后中文一字不差。
2. **发音人需在控制台开通**：未开通的发音人（如 x4_lingxiaoxuan、x4_EnUs_Gavin_assist）报 `11200 licc failed`；默认 `xiaoyan` 通常已开通。换发音人前先去控制台确认。
3. **鉴权签名三要素**：`host: $host\ndate: $date\nGET /v2/tts HTTP/1.1`（ASR 是 /v2/iat），用 APISecret 做 HMAC-SHA256 → base64，再拼 `api_key="...",algorithm="hmac-sha256",headers="host date request-line",signature="..."` 整体 base64。signature 正常 44 字节。
4. **date 必须 GMT/RFC1123 且与服务器时差 <5 分钟**：偏差大报 403；脚本用 `email.utils.formatdate(usegmt=True)`。
5. **TTS mp3 需 `sfl=1`**：`aue=lame` 时不传 sfl 无法流式返回 mp3；脚本已自动设置。
6. **TTS 是单次文本传输**：`data.status` 固定为 2，不支持分段；响应 `data.audio` 是 base64 分片，需累加到 `status=2`。
7. **ASR 音频 16k/8k 单声道 16bit**：脚本用 ffmpeg 转 16k mono s16le，按 1280 字节/帧（40ms）发送，间隔 40ms。
8. **ASR 帧协议**：首帧带 common+business 且 `status=0`，中间帧 `status=1`，结束帧 `status=2`（只发 `{"data":{"status":2}}`）。common/business 只在首帧发。
9. **ASR 识别文本在 `data.result.ws[].cw[].w`**：不是 `data.result.text`；需遍历 ws→cw 拼接。
10. **ASR 单条 audio base64 ≤13000 字节**：1280B PCM 编码后约 1707B，安全。
11. **ASR 最长 60 秒**：超长报 10114；超 10 秒不发数据服务端断开。
12. **会话结束标识**：TTS 收 `data.status=2`、ASR 收 `data.status=2` 才断连接；提前断开会丢音频/结果。

## 文件结构

```
xunfei-speech/
├── SKILL.md
├── scripts/
│   ├── xunfei_speech.py      ← 统一 CLI（2 命令，HMAC 签名 + 手写 WebSocket）
│   ├── config.json           ← APPID/APIKey/APISecret（本地真实，仓库脱敏）
│   └── config.example.json   ← 仓库脱敏模板
└── references/
    └── api.md                ← 接口详细参数、发音人、错误码
```

## 能力边界

- 语音合成：单次文本 <8000 字节（约 2000 汉字）；长文本需自行切分
- 语音听写：单次 ≤60 秒；小语种需切换 `iat-niche-api.xfyun.cn` host（本 skill 未内置切换）
- 声音克隆、音色设计、语音翻译等讯飞其他能力本 skill 未封装
- 实时对话、超拟人合成（cbm01.cn-huabei-1.xf-yun.com）本 skill 未封装
