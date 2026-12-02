# WorkBuddy 语音 Skill 合集

一组给 AI Agent 用的语音能力 Skill，覆盖国内主流 11 家语音服务商。每个 Skill 是一个零依赖的 Python CLI（仅标准库），配一份 `SKILL.md` 让 Agent 自动识别并调用。

特性：

- **零第三方依赖**：纯 Python 标准库，无需 `pip install`，有 WebSocket 需求也手写了客户端
- **Agent 友好**：每个 Skill 都有规范的 `SKILL.md` frontmatter（name + description + 触发词），放到 skills 目录即可被 Agent 自动发现、按用户意图路由
- **统一配置**：所有 Skill 都支持 `config.json` / 环境变量 / `--api-key` 三种方式，优先级一致
- **安全**：仓库内**不含任何真实 API Key**，只有脱敏模板；`.gitignore` 已忽略所有 `config.json`

---

## 快速开始

### 方式一：一行命令安装（推荐，直接发给 Agent 也能用）

把下面任意一条命令发给你的 Agent，或自己执行，即可把 skill 装到 `~/.workbuddy/skills/`：

```bash
# macOS / Linux / Git Bash —— 安装全部 11 个
curl -fsSL https://raw.githubusercontent.com/23xxCh/workbuddy-voice-skills/master/install.sh | bash -s -- --all

# 只装指定的几个
curl -fsSL https://raw.githubusercontent.com/23xxCh/workbuddy-voice-skills/master/install.sh | bash -s -- doubao-voice rime-audio
```

```powershell
# Windows PowerShell —— 安装全部 11 个
irm https://raw.githubusercontent.com/23xxCh/workbuddy-voice-skills/master/install.ps1 | iex

# 只装指定的几个（用环境变量传参）
$env:WB_SKILLS="doubao-voice,rime-audio"; irm https://raw.githubusercontent.com/23xxCh/workbuddy-voice-skills/master/install.ps1 | iex
```

脚本只需 `curl + tar`（Unix）或 PowerShell（Windows），无需 git；已安装的 skill 默认跳过，`--force` / `-Force` 覆盖时会保留你已有的 `config.json`（Key 不丢）。自定义目录用环境变量 `WORKBUDDY_SKILLS_DIR`，其它选项见 `bash install.sh --help` / `install.ps1 -List`。

### 方式二：手动 git clone

```bash
git clone https://github.com/23xxCh/workbuddy-voice-skills.git
cp -r workbuddy-voice-skills/<skill-name> ~/.workbuddy/skills/
```

### 配置 API Key（二选一，装完后做）

```bash
# 方式 A：复制模板填 Key（推荐）
cd ~/.workbuddy/skills/<skill-name>/scripts
cp config.example.json config.json
# 编辑 config.json，把 YOUR_KEY_HERE 换成你的真实 Key

# 方式 B：用环境变量（不落盘）
export DOUBAO_VOICE_API_KEY="你的Key"     # Windows: setx DOUBAO_VOICE_API_KEY "你的Key"
```

配置完成后即可调用，例如：

```bash
python scripts/doubao_voice.py tts --text "你好，世界" --output hello.mp3
```

在 Agent 里直接说「用豆包语音把这段话读出来」，它会自动路由到对应 Skill。

---

## 配置 API Key 的三种方式（优先级从高到低）

1. **命令行参数** `--api-key "你的Key"`（或用 `--config` 指定配置文件，讯飞为三件套）
2. **`scripts/config.json`**：从 `config.example.json` 复制而来，本地保存，**已被 `.gitignore` 忽略，不会进仓库**
3. **环境变量**：见下表各家的环境变量名

注意：部分 Skill 里 `config.json` 的优先级高于环境变量（为了避免系统里残留的其他 Key 干扰），实际以各 Skill 的 `SKILL.md` 说明为准。

⚠️ **绝对不要把填好 Key 的 `config.json` 提交到 Git**。Key 泄露会导致额度被盗刷。

---

## 各厂商 API Key 获取地址

在对应控制台注册/实名后创建 Key，复制到上面的 `config.json` 或环境变量即可。

| 厂商 | 控制台 / Key 获取地址 | Key 类型 | 环境变量 | 备注 |
|---|---|---|---|---|
| 豆包（火山引擎） | https://console.volcengine.com/speech/new/setting/apikeys?projectName=default | `X-Api-Key`（UUID 格式） | `DOUBAO_VOICE_API_KEY` | 新版控制台；还需在「API 服务中心」开通对应模型服务 |
| 小米 MiMo | https://platform.xiaomimimo.com | Token Plan 版 `tp-xxxxx` / 按量版 `sk-xxxxx` | `MIMO_API_KEY` | 本 Skill 用 Token Plan 地址 `token-plan-cn.xiaomimimo.com/v1`，两种 Key 不通用 |
| 模思 MOSS | https://platform.moss.cn | Bearer Token（`sk-`） | `MOSS_API_KEY` | API 地址为 `api.mosi.cn`，控制台是 platform.moss.cn |
| 阿里云百炼 | https://bailian.console.aliyun.com/cn-beijing/model/settings/api-key | DashScope API Key（`sk-`） | `DASHSCOPE_API_KEY` | 各地域 Key 独立，不能跨地域混用 |
| ElevenLabs | https://elevenlabs.io/app/settings/api-keys | `xi-api-key` | `ELEVENLABS_API_KEY` | Key 权限分层，voices/models 列表需单独读权限 |
| 阶跃星辰 StepFun | https://platform.stepfun.com/interface-key | 按量付费 API Key | `STEPFUN_API_KEY` | 按量 Key 走 `api.stepfun.com/v1`，Step Plan 订阅走另一地址 |
| DeepSeek | https://platform.deepseek.com/api_keys | API Key（`sk-`） | `DEEPSEEK_API_KEY` | — |
| 云知声 Unisound | https://maas.unisound.com （控制台 → API Key 管理 → 创建） | API Key（`sk-`） | `UNISOUND_API_KEY` | API 地址 `maas-api.unisound.com/v1` |
| MiniMax 海螺 | https://platform.minimax.cn （国内版） | API Key（`sk-api-` / `sk-cp-`） | `MINIMAX_API_KEY` | 国内版 `api.minimax.cn` 与国际版 `api.minimax.io` 账号不通用；token plan 套餐不支持克隆/设计 |
| Rime | https://app.rime.ai/tokens | API Key | `RIME_API_KEY` | 同一个 Key 覆盖 TTS 和 STT；音色列表端点免费无需 Key |
| 科大讯飞 | https://console.xfyun.cn | **APPID + APIKey + APISecret** 三件套 | `XUNFEI_APP_ID` / `XUNFEI_API_KEY` / `XUNFEI_API_SECRET` | `config.json` 里字段为 `app_id`/`api_key`/`api_secret`；发音人需在控制台单独开通 |

---

## Skills 清单与能力速查

| Skill | 子命令（能力） | 说明 |
|---|---|---|
| [doubao-voice](doubao-voice/) | `tts` `voices` `asr` `translate` `podcast` `voice-clone` `voice-design` `voice-query` `interpreter` `realtime` | 火山引擎豆包语音，覆盖 TTS 3.0 / 音色库 / ASR / 翻译 / 播客 / 复刻 / 设计 / 同传 / 实时语音 |
| [mimo-audio](mimo-audio/) | `tts` `asr` `clone` `design` `voices` | 小米 MiMo，TTS 2.5 / ASR / 音色克隆 / 音色设计，支持情绪与方言 |
| [moss-audio](moss-audio/) | `tts` `voices` `clone` `design` `asr` `dialogue` | 模思 MOSS，含多人对话合成、说话人分离 |
| [bailian-audio](bailian-audio/) | `tts` `asr` `s2s` `clone` `design` `voices` | 阿里云百炼，含 Qwen-Omni 语音对话 S2S |
| [elevenlabs-audio](elevenlabs-audio/) | `tts` `stt` `clone` `voices` `models` | ElevenLabs，scribe_v3 识别 + 词级时间戳字幕 |
| [stepfun-audio](stepfun-audio/) | `tts` `asr` `clone` `voices` | 阶跃星辰，音色丰富、支持情绪/风格/方言标签 |
| [deepseek-audio](deepseek-audio/) | `tts` `asr` | DeepSeek，stella 女声 / tide 男声 |
| [unisound-audio](unisound-audio/) | `tts` `asr` `asr-long` `clone` `design` `voices` | 云知声，含长音频转写（说话人分离）、24 语种 + 12 方言 |
| [minimax-audio](minimax-audio/) | `tts` `asr` `clone` `design` `voices` `upload` | MiniMax 海螺，speech-2.8 / 说话人分离 / SRT-VTT 字幕 |
| [rime-audio](rime-audio/) | `tts` `asr` `voices` `oov` `textnorm` | Rime，Coda 旗舰 + Mist v3 低延迟 / OOV 检查 / 文本规范化 |
| [xunfei-speech](xunfei-speech/) | `tts` `asr` | 科大讯飞，HMAC-SHA256 签名 + 手写 WebSocket |

每个 Skill 内部的 `SKILL.md` 有完整用法和踩坑记录，`references/api.md` 有接口参数详情。

---

## 给 Agent 使用

这套仓库就是为 Agent 调用设计的：

- 每个 Skill 的 `SKILL.md` 都有标准 frontmatter（`name` + `description`），`description` 里写明了触发场景（如「当用户要求用豆包语音合成/语音转文字…时使用」）。Agent 读取后能根据用户意图自动选择对应 Skill。
- 调用方式统一为 `python scripts/<脚本名>.py <子命令> [参数]`，脚本用纯标准库，Agent 可直接执行无需装依赖。
- 用户只需配好 Key（见上），Agent 即可完成 TTS、ASR、克隆等任务。
- 音频处理（如转 16k 单声道 PCM）多数脚本已内置；个别需要 `ffmpeg`（如 Rime/讯飞 STT），按需安装。

---

## 语音 Skill 横评

状态均为真实凭证实测（2026-12），✅ 可用 / ⚠️ 受限 / ❌ 无。

| 厂商 | 语音合成 | 语音识别 | 声音克隆 | 音色设计 | 音色规模 | 实测 |
|---|---|---|---|---|---|---|
| 豆包（火山） | ✅ | ✅ | ✅ | ⚠️ 需预付费音色 | 540 | 10 项 9 项通 |
| 小米 MiMo | ✅ | ✅ | ✅ | ✅ | 8 预置 | 4 项全通 |
| 模思 MOSS | ✅ | ✅ | ✅ | ✅ | 账号音色库 | 6 项全通 |
| 阿里百炼 | ✅ | ✅ | ✅ | ✅ | 多系统音色 | 6 项全通 |
| ElevenLabs | ✅ | ✅ | ✅ | ❌ | 大量 | STT/TTS 通，列表缺权限 |
| 阶跃星辰 | ✅ | ✅ | ✅ | ❌ | 60+ | 4 项全通 |
| DeepSeek | ✅ | ✅ | ❌ | ❌ | 2 | 2 项全通 |
| 云知声 | ✅ | ✅ | ✅ | ✅ | 11 | 6 项全通 |
| MiniMax | ✅ | ✅ | ⚠️ 套餐限制 | ⚠️ 套餐限制 | 327 | 4 通 2 受限 |
| Rime | ✅ | ✅ | ❌ | ❌ | 313+78 | 5 项全通 |
| 科大讯飞 | ✅ | ✅ | ❌ | ❌ | 少量 | 2 项全通 |

按场景选型：

- **中文配音表现力**：豆包（540 音色 + 情绪指令）、MiniMax（speech-2.8 语气词标签）、阶跃星辰（情绪/方言标签）
- **英文/多语种最地道**：ElevenLabs（90+ 语种、词级时间戳字幕）、Rime（Coda 313 音色）—— 注意 Rime 的 TTS 没有中文音色，只做识别
- **要克隆自己的声音**：豆包、小米、MOSS、百炼、云知声五家完整可用；小米每次带样本、其余建一次可复用；MiniMax 被 token plan 套餐挡住
- **长音频/会议转写**：云知声（5 小时 + 说话人分离 + 12 方言）、MOSS（60 分钟）、ElevenLabs（词级字幕）、MiniMax（SRT/VTT）
- **语音对话（S2S）**：仅百炼（Qwen-Omni）
- **播客/同传/翻译**：豆包独有
- **低延迟**：Rime Mist v3（约 37ms）、ElevenLabs turbo（约 100ms）
- **极简够用**：DeepSeek（仅 stella/tide 两音色）、科大讯飞（中文识别一字不差，HMAC 签名鉴权、发音人需单独开通）

一句话总结：全面性豆包最强，克隆/设计最全的是小米、MOSS、百炼、云知声，多语种看 ElevenLabs 和 Rime，长音频转写看云知声，语音对话看百炼。

---

## 目录结构规范

```
skill-name/
├── SKILL.md              # 必需：frontmatter + 使用说明
├── scripts/
│   ├── <脚本>.py          # 可执行 CLI
│   ├── config.json        # 本地真实 Key（.gitignore 忽略，不进仓库）
│   └── config.example.json  # 仓库脱敏模板
├── references/           # 按需加载的参考文档
│   └── api.md
└── assets/               # 输出类素材（可选）
```

---

## 安全说明

- 仓库内**所有** `config.json` 均被 `.gitignore` 忽略，只提交 `config.example.json` 占位模板。
- 已对整个 git 历史做过全量扫描，确认从未提交过任何真实 Key/凭证。
- 使用时请自行保管 Key，不要写入代码、不要提交、不要发给他人。可疑泄露请立即在控制台禁用/重置。
- 各厂商的实名认证、免费额度、计费规则以官方控制台当前说明为准。

## License

本项目采用 [MIT License](LICENSE)，可自由使用、修改、商用，只需保留版权声明。

各语音服务的实际调用需遵守对应厂商的服务条款、实名认证要求与配额/计费规则。
