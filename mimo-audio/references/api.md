# 小米 MiMo 音频 API 参考

## 基础信息

- Base URL：`https://token-plan-cn.xiaomimimo.com/v1`（**必须用这个**，文档示例的 `api.xiaomimimo.com/v1` 用 token-plan key 会 401）
- 接口：`POST {Base URL}/chat/completions`（OpenAI Chat Completions 兼容）
- 鉴权：`Authorization: Bearer <token>`
- 官方文档：
  - ASR：https://mimo.mi.com/docs/zh-CN/quick-start/usage-guide/audio/Speech-Recognition
  - TTS 2.5：https://mimo.mi.com/docs/zh-CN/quick-start/usage-guide/audio/speech-synthesis-v2.5

## 模型清单

（来自 `GET /v1/models` 实测）

| Model ID | 用途 |
|---|---|
| `mimo-v2.5-asr` | 语音识别 |
| `mimo-v2.5-tts` | 预置音色合成（支持唱歌，不支持设计/克隆） |
| `mimo-v2.5-tts-voicedesign` | 文本描述设计音色（不支持唱歌/预置/克隆） |
| `mimo-v2.5-tts-voiceclone` | 音频样本克隆音色（不支持唱歌/预置/设计） |

## 语音识别 ASR

请求体：
```json
{
  "model": "mimo-v2.5-asr",
  "messages": [{
    "role": "user",
    "content": [{
      "type": "input_audio",
      "input_audio": {"data": "data:audio/wav;base64,<BASE64>"}
    }]
  }],
  "asr_options": {"language": "zh"}
}
```
- 音频格式：wav（`audio/wav`）/ mp3（`audio/mpeg`），Base64 后 ≤10MB
- `language`：`auto` / `zh` / `en`，省略则自动检测
- 识别文本：`choices[0].message.content`
- 支持方言：粤语、吴语、闽南语、四川话等；自动标点

## 语音合成 TTS（预置音色）

```json
{
  "model": "mimo-v2.5-tts",
  "messages": [
    {"role": "user", "content": "<风格指令，可选>"},
    {"role": "assistant", "content": "<要合成的文本，必填>"}
  ],
  "audio": {"format": "wav", "voice": "冰糖"}
}
```
- **目标文本必须在 assistant 角色**，user 角色可选（放风格指令或对话历史，不出现在语音中）
- `format`：`wav` / `pcm16`（流式用 pcm16 便于拼接）
- 音频输出：`choices[0].message.audio.data`（base64 wav）

### 预置音色

| 名称 | Voice ID | 语种/性别 |
|---|---|---|
| MiMo-默认 | `mimo_default` | 中国集群=冰糖，其它=Mia |
| 冰糖 | `冰糖` | 中文/女 |
| 茉莉 | `茉莉` | 中文/女 |
| 苏打 | `苏打` | 中文/男 |
| 白桦 | `白桦` | 中文/男 |
| Mia | `Mia` | 英文/女 |
| Chloe | `Chloe` | 英文/女 |
| Milo | `Milo` | 英文/男 |
| Dean | `Dean` | 英文/男 |

## 音色克隆

```json
{
  "model": "mimo-v2.5-tts-voiceclone",
  "messages": [
    {"role": "user", "content": ""},
    {"role": "assistant", "content": "<用克隆音色朗读的文本>"}
  ],
  "audio": {
    "format": "wav",
    "voice": "data:audio/mpeg;base64,<参考音频BASE64>"
  }
}
```
- 参考样本：wav/mp3，Base64 后 ≤10MB；前缀 `data:{MIME};base64,`
- 每次带样本直接合成，无需注册音色槽位
- user 消息可放风格指令

## 音色设计

```json
{
  "model": "mimo-v2.5-tts-voicedesign",
  "messages": [
    {"role": "user", "content": "<音色描述>"},
    {"role": "assistant", "content": "<朗读文本>"}
  ],
  "audio": {"format": "wav", "optimize_text_preview": true}
}
```
- user 消息必填，内容是音色描述（性别/年龄/质感/语气/人设/场景）
- `optimize_text_preview: true` 时可不带 assistant 消息，模型智能润色预览文本
- 描述 1~4 句为佳，中英文均可；避免矛盾特征与后期效果词（混响/EQ）

## 风格控制

两种方式：
- **自然语言控制** → 放 user 消息：如"用轻快上扬的语调报喜，语速稍快"
- **音频标签控制** → 放 assistant 文本里：文本开头加 `(风格)`，句中插 `[标签]`

常用风格标签：
- 基础情绪：开心/悲伤/愤怒/惊讶/委屈/平静/冷漠
- 复合情绪：怅然/欣慰/无奈/愧疚/释然/嫉妒/忐忑/动情
- 语调：温柔/高冷/活泼/严肃/慵懒/俏皮/深沉/干练/凌厉
- 音色：磁性/醇厚/清亮/空灵/稚嫩/苍老/甜美/沙哑
- 人设：夹子音/御姐音/正太音/大叔音/台湾腔
- 方言：东北话/四川话/河南话/粤语
- 角色：孙悟空/林黛玉
- 唱歌：`(唱歌)歌词`（标识 `唱歌`/`sing`/`singing` 等效）
- 细粒度标签：吸气/深呼吸/叹气/笑/轻笑/大笑/抽泣/哽咽/声音颤抖/语速加快 等

## 计费

- TTS / ASR：按量计费，见 https://mimo.mi.com/docs/price/pay-as-you-go
- 音色克隆 / 音色设计：限时免费
- 账单：https://platform.xiaomimimo.com/#/console/usage
