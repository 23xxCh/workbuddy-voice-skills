#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
elevenlabs_audio.py — ElevenLabs 语音能力统一客户端（零依赖，纯标准库）

覆盖 5 个能力：
  stt      语音识别（POST /v1/speech-to-text，scribe_v3，最准）
  tts      语音合成（POST /v1/text-to-speech/{voice_id}）
  clone    音色克隆（POST /v1/voices/add，上传样本）
  voices   音色列表（GET /v1/voices）
  models   模型列表（GET /v1/models）

鉴权：xi-api-key header
优先级：--api-key > scripts/config.json > 环境变量 ELEVENLABS_API_KEY

⚠️ 注意：ElevenLabs 免费 key 有权限限制——库音色 TTS 通常需付费订阅，
   voices/models 读取需对应权限。语音识别（STT）通常可用。各能力实测状态见 SKILL.md。
"""

import argparse
import json
import os
import sys
import urllib.request
import urllib.error
import uuid
from pathlib import Path

API = "https://api.elevenlabs.io/v1"

# 常用官方音色（voice_id -> 名称）
VOICES = {
    "21m00Tcm4TlvDq8ikWAM": "Rachel 女-沉稳",
    "AZnzlk1XvdvUeBnXmlld": "Domi 女-自信",
    "EXAVITQu4vr4xnSDxMaL": "Bella 女-温柔",
    "ErXwobaYiN019PkySvjV": "Antoni 男-低沉",
    "MF3mGyEYCl7XYWbV9V6O": "Elli 女-青春",
    "TxGEqnHWrfWFTfGW9XjX": "Josh 男-深沉",
    "VR6AewLTigWG4xSOukaG": "Arnold 男-浑厚",
    "pNInz6obpgDQGcFmaJgB": "Adam 男-深沉叙事",
    "yoZ06aMxZJJ28mfd3POQ": "Sam 男-年轻",
    "JBFqnCBsd6RMkjVDRZzb": "George 男-磁性叙事",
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
            k = json.loads(cfg.read_text(encoding="utf-8")).get("api_key", "").strip()
            if k and not k.startswith("YOUR_"):
                return k
        except Exception:
            pass
    v = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if v:
        return v
    fail("未找到 API Key：用 --api-key / scripts/config.json / 环境变量 ELEVENLABS_API_KEY 提供")


def request(key, url, body=None, headers=None, method=None, timeout=180, raw=False):
    hdrs = {"xi-api-key": key}
    if headers:
        hdrs.update(headers)
    data = None
    if body is not None:
        if isinstance(body, bytes):
            data = body
        else:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=hdrs,
                                 method=method or ("POST" if data is not None else "GET"))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            content = r.read()
    except urllib.error.HTTPError as e:
        fail("HTTP %d：%s" % (e.code, e.read().decode("utf-8", "replace")[:1200]))
    if raw:
        return content
    try:
        return json.loads(content.decode("utf-8"))
    except Exception:
        fail("响应不是 JSON：" + content[:400].decode("utf-8", "replace"))


# ---------------- stt ----------------
def cmd_stt(args):
    key = get_api_key(args.api_key)
    f = Path(args.audio)
    if not f.exists():
        fail("音频文件不存在：" + str(f))
    b = "----el" + uuid.uuid4().hex
    payload = b"".join([
        ("--%s\r\nContent-Disposition: form-data; name=\"model_id\"\r\n\r\n%s\r\n" % (b, args.model)).encode(),
        ("--%s\r\nContent-Disposition: form-data; name=\"file\"; filename=\"%s\"\r\nContent-Type: application/octet-stream\r\n\r\n" % (b, f.name)).encode(),
        f.read_bytes(),
        ("\r\n--%s--\r\n" % b).encode(),
    ])
    d = request(key, API + "/speech-to-text", body=payload,
                headers={"Content-Type": "multipart/form-data; boundary=" + b},
                method="POST", timeout=300)
    text = d.get("text", "")
    if not text:
        fail("STT 未返回文本：" + json.dumps(d, ensure_ascii=False)[:400])
    print(text)
    if args.verbose:
        print("[语种] %s (置信度 %.3f)" % (d.get("language_code"), d.get("language_probability", 0)))
        if args.srt:
            srt = []
            for i, w in enumerate(d.get("words", []), 1):
                def ts(x):
                    m, s = divmod(x, 60)
                    return "%02d:%05.2f" % (int(m), s)
                srt.append("%d\n%s --> %s\n%s\n" % (i, ts(w["start"]), ts(w["end"]), w["text"]))
            Path(args.srt).write_text("\n".join(srt), encoding="utf-8")
            print("[字幕] " + args.srt)


# ---------------- tts ----------------
def cmd_tts(args):
    key = get_api_key(args.api_key)
    body = {"text": args.text, "model_id": args.model}
    if args.style:
        body["voice_settings"] = {"stability": args.stability, "similarity_boost": args.similarity}
    fmt = args.output_format
    raw = request(key, API + "/text-to-speech/" + args.voice,
                  body=body,
                  headers={"Accept": "audio/mpeg" if "mp3" in fmt else "audio/*"},
                  method="POST", timeout=240, raw=True)
    Path(args.output).write_bytes(raw)
    print("[TTS] %s / %s -> %s (%d bytes)" % (args.model, args.voice, args.output, len(raw)))


# ---------------- clone ----------------
def cmd_clone(args):
    key = get_api_key(args.api_key)
    files = args.sample.split(",")
    b = "----el" + uuid.uuid4().hex
    parts = [("--%s\r\nContent-Disposition: form-data; name=\"name\"\r\n\r\n%s\r\n" % (b, args.name)).encode()]
    for fp in files:
        f = Path(fp)
        if not f.exists():
            fail("样本文件不存在：" + fp)
        ext = f.suffix.lower().lstrip(".") or "mp3"
        parts.append(("--%s\r\nContent-Disposition: form-data; name=\"files\"; filename=\"%s\"\r\nContent-Type: audio/%s\r\n\r\n" % (b, f.name, "mpeg" if ext == "mp3" else ext)).encode())
        parts.append(f.read_bytes())
        parts.append(("\r\n").encode())
    parts.append(("--%s--\r\n" % b).encode())
    d = request(key, API + "/voices/add", body=b"".join(parts),
                headers={"Content-Type": "multipart/form-data; boundary=" + b},
                method="POST", timeout=300)
    vid = d.get("voice_id") if isinstance(d, dict) else None
    if not vid:
        fail("音色克隆未返回 voice_id：" + json.dumps(d, ensure_ascii=False)[:500])
    print("[音色克隆] voice_id: " + vid)
    print("之后用 tts --voice %s 合成" % vid)


# ---------------- voices ----------------
def cmd_voices(args):
    key = get_api_key(args.api_key)
    d = request(key, API + "/voices", timeout=60)
    voices = d.get("voices", [])
    print("账号音色（共 %d 个）：" % len(voices))
    for v in voices:
        print("  %-24s %s" % (v.get("voice_id", ""), v.get("name", "")))
    if not voices:
        print("（若报 401，说明 key 缺 voices_read 权限）")


# ---------------- models ----------------
def cmd_models(args):
    key = get_api_key(args.api_key)
    d = request(key, API + "/models", timeout=60)
    models = d if isinstance(d, list) else d.get("models", [])
    print("可用模型：")
    for m in models:
        print("  %-28s %s" % (m.get("model_id", ""), m.get("name", "")))


def build_parser():
    p = argparse.ArgumentParser(
        description="ElevenLabs 语音能力统一客户端（STT/TTS/音色克隆/音色列表/模型列表）")
    p.add_argument("--api-key", help="API Key（优先级最高）")
    sub = p.add_subparsers(dest="cmd")

    s = sub.add_parser("stt", help="语音识别：音频 -> 文字（scribe_v3）")
    s.add_argument("--audio", required=True, help="音频文件")
    s.add_argument("--model", default="scribe_v3", help="STT 模型（默认 scribe_v3）")
    s.add_argument("--verbose", action="store_true", help="打印语种置信度")
    s.add_argument("--srt", help="导出词级时间戳字幕到指定 srt 文件（需 --verbose）")
    s.set_defaults(func=cmd_stt)

    t = sub.add_parser("tts", help="语音合成：文本 -> 音频（注意免费 key 可能无权限）")
    t.add_argument("--text", required=True, help="待合成文本")
    t.add_argument("--voice", default="JBFqnCBsd6RMkjVDRZzb", help="音色 voice_id（见 voices 命令）")
    t.add_argument("--model", default="eleven_v4", help="模型（eleven_v4 / eleven_multilingual_v2 等）")
    t.add_argument("--output-format", default="mp3_44100_128", help="输出格式")
    t.add_argument("--output", default="elevenlabs_tts.mp3", help="输出文件")
    t.add_argument("--style", action="store_true", help="启用稳定性/相似度控制")
    t.add_argument("--stability", type=float, default=0.5)
    t.add_argument("--similarity", type=float, default=0.75)
    t.set_defaults(func=cmd_tts)

    c = sub.add_parser("clone", help="音色克隆：上传样本 -> voice_id")
    c.add_argument("--sample", required=True, help="样本音频文件，多个用逗号分隔")
    c.add_argument("--name", required=True, help="音色名称")
    c.set_defaults(func=cmd_clone)

    v = sub.add_parser("voices", help="账号音色列表")
    v.set_defaults(func=cmd_voices)

    m = sub.add_parser("models", help="可用模型列表")
    m.set_defaults(func=cmd_models)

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
