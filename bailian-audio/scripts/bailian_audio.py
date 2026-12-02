#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bailian_audio.py — 阿里云百炼语音能力统一客户端（零依赖，纯标准库）

覆盖 6 个能力：
  tts      语音合成（Qwen-Audio-TTS / CosyVoice，文本 -> 语音文件）
  asr      语音识别（本地音频 -> 文字）
  s2s      语音对话（Qwen-Omni，文本或音频输入 -> 语音回复，文件模式）
  clone    音色复刻（音频样本 -> 可复用 voice_id）
  design   音色设计（文字描述 -> 可复用 voice_id + 预览音频）
  voices   音色列表（系统音色 + 账号自定义音色）

鉴权优先级：
  1) --api-key 参数
  2) 本脚本同级目录 config.json 的 {"api_key": "..."}（显式预置，优先于环境变量）
  3) 环境变量 DASHSCOPE_API_KEY
  4) 环境变量 BAILIAN_API_KEY

Endpoint（华北2 北京，老域名 dashscope.aliyuncs.com 实测可用，无需 WorkspaceId）：
  TTS        POST https://dashscope.aliyuncs.com/api/v1/services/audio/tts/SpeechSynthesizer
  ASR        POST https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation
  S2S/Chat   POST https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions
  Voices     POST https://dashscope.aliyuncs.com/api/v1/services/audio/tts/customization
"""

import argparse
import base64
import json
import os
import struct
import sys
import urllib.request
import urllib.error
from pathlib import Path

API = "https://dashscope.aliyuncs.com"
EP_TTS = API + "/api/v1/services/audio/tts/SpeechSynthesizer"
EP_ASR = API + "/api/v1/services/aigc/multimodal-generation/generation"
EP_S2S = API + "/compatible-mode/v1/chat/completions"
EP_VOICES = API + "/api/v1/services/audio/tts/customization"

DEFAULT_TTS_MODEL = "qwen-audio-3.1-tts-flash"
DEFAULT_TTS_VOICE = "longanhuan_v3.1"
DEFAULT_ASR_MODEL = "qwen-audio-3.1-asr-flash"
DEFAULT_S2S_MODEL = "qwen3.5-omni-flash"
DEFAULT_S2S_VOICE = "Tina"

SYSTEM_VOICES = {
    "qwen-audio-3.1-tts-flash/plus": [
        ("longanhuan_v3.1", "龙安欢_v3.1 女-活泼欢快"),
        ("longanlingxin_v3.1", "龙安灵心_v3.1 女-知心温暖"),
        ("longanfengyue_v3.1", "龙安风悦_v3.1 女-自然亲切"),
        ("xunanchuan_v3.1", "许南川 男-深情"),
    ],
    "qwen-audio-3.0-tts-flash/plus": [
        ("longanlingxin", "龙安灵心 女-知心温暖"),
        ("longanlufeng", "龙安鲁风 男-明亮开朗"),
        ("longanfengyue", "龙安风悦 女-自然亲切"),
        ("longanyuanfei", "龙安元妃 女-高傲妃子"),
        ("longanlingxi", "龙安灵希 女-可爱甜美"),
        ("longanxiaoxin", "龙安小昕 女-亲切活泼"),
        ("longjielidou_v3.6", "龙杰力豆 男童-天真"),
        ("longpaopao_v3.6", "龙泡泡 女童-软糯可爱"),
        ("longhuohuo_v3.6", "龙火火 男-顽皮少年"),
        ("longchuanshu_v3.6", "龙川叔 男-川普大叔"),
    ],
    "cosyvoice-v2": [
        ("longwan", "龙婉 女"),
        ("longyuan", "龙渊 男"),
        ("longfei", "龙飞 男"),
        ("longbai", "龙白 男"),
        ("longjie", "龙杰 男"),
        ("xiaoxiao", "晓晓 女"),
    ],
    "qwen-omni / qwen3.5-omni（S2S）": [
        ("Tina", "甜甜"), ("Cindy", "林欣宜 台湾"), ("Cici", "绵绵"),
        ("Ryan", "甜茶"), ("Mia", "舒然"), ("Evan", "江晨"),
        ("Cherry", "芊悦"), ("Jennifer", "詹妮弗 美语"), ("Rocky", "阿强 粤语"),
        ("Sunny", "晴儿 四川话"), ("Dylan", "晓东 北京话"), ("Peter", "李彼得 天津话"),
    ],
}


def fail(msg):
    print("[错误] " + msg, file=sys.stderr)
    sys.exit(1)


def get_api_key(cli_key=None):
    if cli_key:
        return cli_key
    cfg = Path(__file__).with_name("config.json")
    if cfg.exists():
        try:
            data = json.loads(cfg.read_text(encoding="utf-8"))
            k = data.get("api_key", "").strip()
            if k and not k.startswith("YOUR_"):
                return k
        except Exception:
            pass
    for env in ("DASHSCOPE_API_KEY", "BAILIAN_API_KEY"):
        v = os.environ.get(env, "").strip()
        if v:
            return v
    fail("未找到 API Key：用 --api-key / scripts/config.json / 环境变量 DASHSCOPE_API_KEY 提供")


def post(url, api_key, body, timeout=180, want_json=True, headers=None):
    hdrs = {"Authorization": "Bearer " + api_key, "Content-Type": "application/json"}
    if headers:
        hdrs.update(headers)
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=hdrs, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:1200]
        fail("HTTP %d：%s" % (e.code, detail))
    if want_json:
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            fail("期望 JSON 但解析失败：" + raw[:500].decode("utf-8", "replace"))
    return raw


def audio_uri(path):
    """本地文件 -> Base64 Data URI；http(s) URL 原样返回。"""
    p = str(path)
    if p.startswith("http://") or p.startswith("https://"):
        return p
    f = Path(p)
    if not f.exists():
        fail("音频文件不存在：" + p)
    raw = f.read_bytes()
    ext = f.suffix.lower().lstrip(".") or "wav"
    if ext == "mp3":
        mime = "audio/mpeg"
    elif ext in ("m4a", "mp4"):
        mime = "audio/mp4"
    else:
        mime = "audio/wav"
    return "data:%s;base64,%s" % (mime, base64.b64encode(raw).decode("ascii"))


def download(url, out_path):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        raw = resp.read()
    save_audio(raw, out_path)
    return len(raw)


def save_audio(raw, out_path):
    """保存音频，必要时把裸 PCM(int16) 补成 WAV。"""
    if not raw[:4] == b"RIFF":
        raw = pcm_to_wav(raw)
    Path(out_path).write_bytes(raw)


def pcm_to_wav(pcm, sample_rate=24000, channels=1, bits=16):
    """给裸 PCM 数据补标准 WAV 头。"""
    data_size = len(pcm)
    byte_rate = sample_rate * channels * bits // 8
    block_align = channels * bits // 8
    header = b"RIFF" + struct.pack("<I", 36 + data_size) + b"WAVE"
    header += b"fmt " + struct.pack("<IHHIIHH", 16, 1, channels, sample_rate, byte_rate, block_align, bits)
    header += b"data" + struct.pack("<I", data_size)
    return header + pcm


# ---------------- tts ----------------
def cmd_tts(args):
    key = get_api_key(args.api_key)
    body = {
        "model": args.model,
        "input": {
            "text": args.text,
            "voice": args.voice,
            "format": args.format,
            "sample_rate": args.sample_rate,
        },
    }
    if args.instruction:
        body["input"]["instruction"] = args.instruction
    if args.language_hints:
        body["input"]["language_hints"] = args.language_hints.split(",")
    d = post(EP_TTS, key, body, timeout=240)
    aud = d.get("output", {}).get("audio", {})
    url = aud.get("url")
    if not url:
        fail("TTS 未返回音频 URL：" + json.dumps(d, ensure_ascii=False)[:500])
    n = download(url, args.output)
    print("[TTS] %s / %s -> %s (%d bytes)" % (args.model, args.voice, args.output, n))


# ---------------- asr ----------------
def cmd_asr(args):
    key = get_api_key(args.api_key)
    body = {
        "model": args.model,
        "input": {"messages": [{
            "role": "user",
            "content": [{"type": "input_audio", "input_audio": {"data": audio_uri(args.audio)}}],
        }]},
        "parameters": {"format": args.format},
    }
    if args.sample_rate:
        body["parameters"]["sample_rate"] = str(args.sample_rate)
    if args.language_hints:
        body["parameters"]["language_hints"] = args.language_hints.split(",")
    if args.diarize:
        body["parameters"]["speaker_diarization_enabled"] = True
    d = post(EP_ASR, key, body, timeout=240, headers={"X-DashScope-SSE": "disable"})
    out = d.get("output", {})
    text = out.get("text", "")
    if not text:
        fail("ASR 未返回文本：" + json.dumps(d, ensure_ascii=False)[:500])
    print(text)
    if args.diarize and out.get("sentences"):
        for s in out["sentences"]:
            print("[说话人 %s] %s" % (s.get("speaker_id", "?"), s.get("text", "")))


# ---------------- s2s ----------------
def s2s_stream(key, messages, model, voice, want_audio=True):
    body = {
        "model": model,
        "messages": messages,
        "modalities": ["text", "audio"] if want_audio else ["text"],
        "audio": {"voice": voice, "format": "wav"},
        "stream": True,
    }
    hdrs = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    req = urllib.request.Request(EP_S2S, data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
                                 headers=hdrs, method="POST")
    text, audio = "", ""
    try:
        resp = urllib.request.urlopen(req, timeout=300)
    except urllib.error.HTTPError as e:
        fail("S2S HTTP %d：%s" % (e.code, e.read().decode("utf-8", "replace")[:1000]))
    with resp:
        for line in resp:
            s = line.decode("utf-8", "replace").strip()
            if not s.startswith("data:"):
                continue
            s = s[5:].strip()
            if s == "[DONE]":
                break
            try:
                d = json.loads(s)
            except Exception:
                continue
            ch = d.get("choices", [])
            if not ch:
                continue
            delta = ch[0].get("delta", {})
            if delta.get("content"):
                text += delta["content"]
            a = delta.get("audio")
            if a and isinstance(a, dict) and a.get("data"):
                audio += a["data"]
    return text, audio


def cmd_s2s(args):
    key = get_api_key(args.api_key)
    content = []
    if args.audio:
        content.append({"type": "input_audio",
                        "input_audio": {"data": audio_uri(args.audio), "format": "wav"}})
    if args.text:
        content.append({"type": "text", "text": args.text})
    if not content:
        fail("s2s 需要 --text 或 --audio 至少一个")
    messages = [{"role": "user", "content": content}]
    if args.instruction:
        messages.insert(0, {"role": "system", "content": args.instruction})
    text, audio = s2s_stream(key, messages, args.model, args.voice)
    if text:
        print("[对话文本] " + text)
    if audio:
        raw = base64.b64decode(audio)
        save_audio(raw, args.output)
        print("[S2S] 语音 -> %s (%d bytes)" % (args.output, len(raw)))
    elif args.output:
        fail("S2S 未返回音频数据")


# ---------------- clone ----------------
def cmd_clone(args):
    key = get_api_key(args.api_key)
    body = {
        "model": "voice-enrollment",
        "input": {
            "action": "create_voice",
            "target_model": args.model,
            "prefix": args.prefix,
            "audio": audio_uri(args.sample),
            "language_hints": [args.lang],
        },
    }
    d = post(EP_VOICES, key, body, timeout=300)
    out = d.get("output", {})
    vid = out.get("voice_id")
    if not vid:
        fail("音色复刻未返回 voice_id：" + json.dumps(d, ensure_ascii=False)[:500])
    print("[音色复刻] voice_id: " + vid)
    print("绑定模型: %s（合成时 tts 必须用同一 --model）" % args.model)
    if out.get("preview_audio", {}).get("data"):
        raw = base64.b64decode(out["preview_audio"]["data"])
        save_audio(raw, args.preview)
        print("[预览音频] " + args.preview)


# ---------------- design ----------------
def cmd_design(args):
    key = get_api_key(args.api_key)
    body = {
        "model": "voice-enrollment",
        "input": {
            "action": "create_voice",
            "target_model": args.model,
            "prefix": args.prefix,
            "voice_prompt": args.prompt,
            "preview_text": args.preview_text,
            "language_hints": [args.lang],
        },
    }
    d = post(EP_VOICES, key, body, timeout=300)
    out = d.get("output", {})
    vid = out.get("voice_id")
    if not vid:
        fail("音色设计未返回 voice_id：" + json.dumps(d, ensure_ascii=False)[:500])
    print("[音色设计] voice_id: " + vid)
    print("绑定模型: %s（合成时 tts 必须用同一 --model）" % args.model)
    if out.get("preview_audio", {}).get("data"):
        raw = base64.b64decode(out["preview_audio"]["data"])
        save_audio(raw, args.preview)
        print("[预览音频] " + args.preview)


# ---------------- voices ----------------
def cmd_voices(args):
    if args.custom:
        key = get_api_key(args.api_key)
        body = {"model": "voice-enrollment",
                "input": {"action": "list_voice", "page_size": args.limit}}
        d = post(EP_VOICES, key, body, timeout=120)
        out = d.get("output", {})
        print("账号自定义音色（共 %s 个）：" % out.get("total_count", "?"))
        for v in out.get("voice_list", []):
            print("  %-60s model=%-28s status=%s" % (
                v.get("voice_id", ""), v.get("target_model", ""), v.get("status", "")))
    else:
        for model, voices in SYSTEM_VOICES.items():
            print("\n[%s]" % model)
            for vid, name in voices:
                print("  %-24s %s" % (vid, name))
        print("\n提示：加 --custom 查看账号下已创建的复刻/设计音色")


def build_parser():
    p = argparse.ArgumentParser(
        description="阿里云百炼语音能力统一客户端（TTS/ASR/S2S/音色复刻/音色设计/音色列表）")
    p.add_argument("--api-key", help="API Key（优先级最高）")
    sub = p.add_subparsers(dest="cmd")

    t = sub.add_parser("tts", help="语音合成：文本 -> 语音文件")
    t.add_argument("--text", required=True, help="待合成文本")
    t.add_argument("--voice", default=DEFAULT_TTS_VOICE, help="音色（如 longanhuan_v3.1）")
    t.add_argument("--model", default=DEFAULT_TTS_MODEL, help="TTS 模型")
    t.add_argument("--format", default="wav", help="音频格式 wav/mp3")
    t.add_argument("--sample-rate", type=int, default=24000, help="采样率")
    t.add_argument("--instruction", help="自然语言指令控制语速/情感/方言")
    t.add_argument("--language-hints", help="语种提示，逗号分隔（方言如 zh-sh）")
    t.add_argument("--output", default="bailian_tts.wav", help="输出文件")
    t.set_defaults(func=cmd_tts)

    a = sub.add_parser("asr", help="语音识别：本地音频/URL -> 文字")
    a.add_argument("--audio", required=True, help="音频文件路径或公网 URL")
    a.add_argument("--model", default=DEFAULT_ASR_MODEL, help="ASR 模型")
    a.add_argument("--format", default="wav", help="音频格式")
    a.add_argument("--sample-rate", type=int, help="采样率（与实际一致）")
    a.add_argument("--language-hints", help="语种提示，逗号分隔")
    a.add_argument("--diarize", action="store_true", help="开启说话人分离")
    a.set_defaults(func=cmd_asr)

    s = sub.add_parser("s2s", help="语音对话：文本/音频输入 -> 语音回复（Qwen-Omni 文件模式）")
    s.add_argument("--text", help="输入文本")
    s.add_argument("--audio", help="输入音频文件（语音对话）")
    s.add_argument("--model", default=DEFAULT_S2S_MODEL, help="Omni 模型")
    s.add_argument("--voice", default=DEFAULT_S2S_VOICE, help="输出音色（如 Tina）")
    s.add_argument("--instruction", help="system 提示词，控制回复风格")
    s.add_argument("--output", default="bailian_s2s.wav", help="输出语音文件")
    s.set_defaults(func=cmd_s2s)

    c = sub.add_parser("clone", help="音色复刻：音频样本 -> 可复用 voice_id")
    c.add_argument("--sample", required=True, help="参考音频文件（10~20秒清晰人声）或公网 URL")
    c.add_argument("--prefix", default="clone", help="音色名前缀（字母数字，≤10字符）")
    c.add_argument("--model", default=DEFAULT_TTS_MODEL, help="绑定目标模型")
    c.add_argument("--lang", default="zh", help="样本语种提示 zh/en/ja/ko 等")
    c.add_argument("--preview", default="bailian_clone_preview.wav", help="预览音频输出")
    c.set_defaults(func=cmd_clone)

    d = sub.add_parser("design", help="音色设计：文字描述 -> 可复用 voice_id")
    d.add_argument("--prompt", required=True, help="声音描述（如：沉稳的中年男声，低沉磁性）")
    d.add_argument("--preview-text", default="各位听众朋友，大家好，欢迎收听晚间新闻。",
                   help="预览文本（15~200字，中英文）")
    d.add_argument("--prefix", default="design", help="音色名前缀（字母数字，≤10字符）")
    d.add_argument("--model", default=DEFAULT_TTS_MODEL, help="绑定目标模型")
    d.add_argument("--lang", default="zh", help="语种提示")
    d.add_argument("--preview", default="bailian_design_preview.wav", help="预览音频输出")
    d.set_defaults(func=cmd_design)

    v = sub.add_parser("voices", help="音色列表（系统音色；--custom 查账号自定义音色）")
    v.add_argument("--custom", action="store_true", help="列出账号下复刻/设计的音色")
    v.add_argument("--limit", type=int, default=20, help="自定义音色每页数量")
    v.set_defaults(func=cmd_voices)

    return p


def main():
    p = build_parser()
    args = p.parse_args()
    if not args.cmd:
        p.print_help()
        return
    args.func(args)


if __name__ == "__main__":
    main()
