# 科大讯飞语音 API 参考

## 鉴权（HMAC-SHA256 签名）

TTS 和 ASR 使用同一套鉴权。三件套：APPID、APIKey、APISecret（32 位字符串，控制台获取）。

签名步骤：
1. `date` = 当前 GMT 时间，RFC1123 格式（如 `Thu, 01 Aug 2019 01:53:21 GMT`），与服务器时差 <5 分钟
2. `signature_origin` = `host: $host\ndate: $date\nGET $path HTTP/1.1`（冒号后一个空格，\n 换行）
3. `signature` = base64(hmac_sha256(signature_origin, APISecret))，正常 44 字节
4. `authorization_origin` = `api_key="$key", algorithm="hmac-sha256", headers="host date request-line", signature="$signature"`
5. `authorization` = base64(authorization_origin)
6. URL = `wss://$host$path?authorization=<urlencode>&date=<urlencode>&host=<host>`

握手成功 HTTP 101。失败：401 签名问题、403 时钟偏移/IP 白名单。

---

## 1. 在线语音合成（流式版）

- 地址：`wss://tts-api.xfyun.cn/v2/tts`
- 请求行：`GET /v2/tts HTTP/1.1`
- 响应：JSON 文本帧，音频在 `data.audio`（base64）

### 请求（一次发送）

```json
{
  "common": {"app_id": "APPID"},
  "business": {
    "aue": "lame", "sfl": 1, "auf": "audio/L16;rate=16000",
    "vcn": "xiaoyan", "speed": 50, "volume": 50, "pitch": 50, "tte": "utf8"
  },
  "data": {"status": 2, "text": "<base64 UTF-8 文本>"}
}
```

### business 参数

| 参数 | 必传 | 取值 | 说明 |
|---|---|---|---|
| `aue` | 是 | raw / lame / opus / opus-wb / speex 系列 | 音频编码；lame=mp3 需配 sfl=1 |
| `sfl` | 否 | 1 | aue=lame 时开启流式 mp3 |
| `auf` | 否 | audio/L16;rate=8000 或 16000 | 采样率，默认 16k |
| `vcn` | 是 | 发音人 ID | 需在控制台开通，如 xiaoyan、x4_* |
| `speed` | 否 | 0-100，默认 50 | 语速 |
| `volume` | 否 | 0-100，默认 50 | 音量 |
| `pitch` | 否 | 0-100，默认 50 | 音高 |
| `tte` | 否 | UTF8/GBK/BIG5/UNICODE/GB18030 | **文本编码，中文必传 UTF8** |
| `reg` | 否 | 0/1/2 | 英文发音方式 |
| `rdn` | 否 | 0/1/2/3 | 数字发音方式 |
| `bgs` | 否 | 0/1 | 背景音 |

### data 参数

- `text`：文本 base64 编码，原始 ≤8000 字节（约 2000 汉字）
- `status`：固定 2（单次传输，不支持分段）

### 响应

```json
{"code":0,"message":"success","sid":"tts...","data":{"audio":"<base64>","ced":"14","status":2}}
```

- `data.audio`：base64 音频分片，需累加
- `data.status`：1 合成中，2 结束（收到即断连接）
- `sid`：仅首帧返回
- **注意**：服务端可能返回 data 为 null 的帧，直接忽略

### 发音人（部分）

| 类别 | 发音人 vcn |
|---|---|
| 中文通用 | xiaoyan、xiaoyuan、xiaofeng、xiaomeng |
| 中文新一代 | x4_lingxiaoxuan、x4_lingfeizhe、x4_lingfeichen、x4_lingxiaoqi、x4_yilin |
| 英文 | x4_EnUs_Gavin_assist、x4_EnUk_Ashleigh_assist |
| 日语 | x2_JaJp_ZhongCun、x2_JaJp_Otoya |
| 韩语 | x2_KoKr_Miya、x2_KoKr_Kyung |
| 粤语 | x3_xiaoyue |
| 小语种 | x2_FrRgM_Lisa(法)、x2_DeDe_Christiane(德)、x2_SpEs_Aurora(西) 等 |

发音人需在控制台开通，否则 `11200 licc failed`。

---

## 2. 语音听写（流式版）

- 地址：`wss://iat-api.xfyun.cn/v2/iat`（中英文推荐）；备用 `wss://ws-api.xfyun.cn/v2/iat`；小语种 `wss://iat-niche-api.xfyun.cn/v2/iat`
- 请求行：`GET /v2/iat HTTP/1.1`
- 音频：16k 或 8k、16bit、单声道；pcm/speex/mp3（mp3 仅普通话和英文）；最长 60s

### 帧协议

首帧（status=0，带 common+business）：
```json
{
  "common": {"app_id": "APPID"},
  "business": {"language": "zh_cn", "domain": "iat", "accent": "mandarin", "ptt": 1},
  "data": {"status": 0, "format": "audio/L16;rate=16000", "encoding": "raw", "audio": "<base64>"}
}
```

中间帧（status=1，只有 data）：
```json
{"data": {"status": 1, "format": "audio/L16;rate=16000", "encoding": "raw", "audio": "<base64>"}}
```

结束帧（status=2）：
```json
{"data": {"status": 2}}
```

- PCM 16k 推荐 1280 字节/帧，间隔 40ms
- 单条 audio base64 ≤13000 字节
- `common`/`business` 只在首帧发

### business 参数

| 参数 | 必传 | 取值 | 说明 |
|---|---|---|---|
| `language` | 是 | zh_cn / en_us / 小语种 | 语种 |
| `domain` | 是 | iat / xfime-mianqie / medical 等 | 领域，默认 iat 日常用语 |
| `accent` | 是 | mandarin / 方言值 | 方言，需控制台开通 |
| `ptt` | 否 | 0/1，默认 1 | 标点（仅中文） |
| `dwa` | 否 | wpgs | 动态修正，仅中文普通话，需开通 |
| `eos` | 否 | 毫秒，默认 2000 | 后端点静默时间，可设到 10000 |
| `nbest` | 否 | 1-5 | 句子多候选 |
| `wbest` | 否 | 1-5 | 词语多候选 |
| `rlang` | 否 | zh-cn / zh-hk | 字体 |
| `vinfo` | 否 | 0/1 | 端点偏移信息 |

### data 参数

- `format`：audio/L16;rate=16000 或 8000
- `encoding`：raw / speex / speex-wb / lame(mp3)
- `audio`：base64 音频
- `status`：0 首帧 / 1 中间 / 2 结束

### 响应

```json
{
  "code":0,"message":"success","sid":"iat...",
  "data":{
    "status":1,
    "result":{
      "sn":1,"ls":false,
      "ws":[{"bg":53,"cw":[{"w":"你好"},{"w":"世界"}]}]
    }
  }
}
```

- 识别文本在 `data.result.ws[].cw[].w`，需遍历拼接
- `data.status`：0/1/2，收到 2 为最终结果
- 动态修正时 `result.pgs`=apd(追加)/rpl(替换)，`result.rg` 为替换范围
- `code` 非 0 见错误码

---

## 错误码

| 码 | 含义 |
|---|---|
| 10005 | appid 授权失败 |
| 10007 | 参数值非法 |
| 11200 | 功能未授权/发音人未开通/调用量超限 |
| 11201/11202/11203 | 日流控/秒级流控/授权过期 |
| 10163 | 缺少必传参数或参数不合法 |
| 10165 | status 非法（首帧必须 status=0） |
| 10114 | ASR 会话超 60s |
| 10200 | 10s 未发送数据超时 |
| 10313 | appid 为空或不匹配 APIKey |
| 10043 | 音频解码失败 |

---

## 参考文档

- 在线语音合成：https://www.xfyun.cn/doc/tts/online_tts/API.html
- 语音听写流式版：https://xfyun.cn/doc/asr/voicedictation/API.html
- 错误码：https://www.xfyun.cn/document/error-code
- 控制台：https://console.xfyun.cn/
