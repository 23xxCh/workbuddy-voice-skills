#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
deepseek_audio.py — DeepSeek 语音能力统一客户端（零依赖，纯标准库）

覆盖 2 个能力：
  tts   语音合成（POST /v1/tools/tts，文本 -> 音频文件，音色 stella 女 / tide 男）
  asr   语音识别（POST /v1/tools/asr，multipart 上传 -> 文字）

鉴权优先级：
  1) --api-key 参数
  2) scripts/config.json 的 {"api_key": "..."}（显式预置优先）
  3) 环境变量 DEEPSEEK_API_KEY
"""

import argparse
import json
import os
import struct
import sys
import urllib.request
import urllib.error
import uuid
from pathlib import Path

API = "https://api.deepseek.com"
EP_TTS = API + "/v1/tools/tts"
EP_ASR = API + "/v1/tools/asr"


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
    v = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if v:
        return v
    fail("未找到 API Key：用 --api-key / scripts/config.json / 环境变量 DEEPSEEK_API_KEY 提供")


def pcm_to_wav(pcm, sample_rate=24000, channels=1, bits=16):
    n = len(pcm)
    hdr = b"RIFF" + struct.pack("<I", 36 + n) + b"WAVE"
    hdr += b"fmt " + struct.pack("<IHHIIHH", 16, 1, channels, sample_rate,
                                 sample_rate * channels * bits // 8, channels * bits // 8, bits)
    hdr += b"data" + struct.pack("<I", n)
    return hdr + pcm


def save_audio(raw, out_path, fmt):
    if fmt == "pcm":
        raw = pcm_to_wav(raw)
    Path(out_path).write_bytes(raw)


# ---------------- tts ----------------
def cmd_tts(args):
    key = get_api_key(args.api_key)
    body = {"text": args.text, "voice_id": args.voice, "format": args.format}
    if not args.filter_markdown:
        body["filter_markdown"] = False
    req = urllib.request.Request(
        EP_TTS, data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            raw = r.read()
            ctype = r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        fail("HTTP %d：%s" % (e.code, e.read().decode("utf-8", "replace")[:1000]))
    save_audio(raw, args.output, args.format)
    print("[TTS] %s / %s -> %s (%d bytes, %s)" % (
        "pcm" if args.format == "pcm" else "wav", args.voice, args.output, len(raw), ctype))


# ---------------- asr ----------------
def cmd_asr(args):
    key = get_api_key(args.api_key)
    f = Path(args.audio)
    if not f.exists():
        fail("音频文件不存在：" + str(f))
    b = "----ds" + uuid.uuid4().hex
    payload = b"".join([
        ("--%s\r\nContent-Disposition: form-data; name=\"file\"; filename=\"%s\"\r\nContent-Type: audio/wav\r\n\r\n" % (b, f.name)).encode(),
        f.read_bytes(),
        ("\r\n--%s--\r\n" % b).encode(),
    ])
    req = urllib.request.Request(
        EP_ASR, data=payload,
        headers={"Authorization": "Bearer " + key, "Content-Type": "multipart/form-data; boundary=" + b},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            d = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        fail("HTTP %d：%s" % (e.code, e.read().decode("utf-8", "replace")[:1000]))
    print(d.get("text", ""))
    if args.verbose:
        print("[时长] %s ms  [request_id] %s" % (d.get("duration_ms"), d.get("request_id")))


def build_parser():
    p = argparse.ArgumentParser(description="DeepSeek 语音能力统一客户端（TTS / ASR）")
    p.add_argument("--api-key", help="API Key（优先级最高）")
    sub = p.add_subparsers(dest="cmd")

    t = sub.add_parser("tts", help="语音合成：文本 -> 音频文件")
    t.add_argument("--text", required=True, help="待合成文本")
    t.add_argument("--voice", default="stella", choices=["stella", "tide"],
                   help="音色：stella 女声 / tide 男声（默认 stella）")
    t.add_argument("--format", default="wav", choices=["wav", "pcm"], help="输出格式")
    t.add_argument("--output", default="deepseek_tts.wav", help="输出文件")
    t.add_argument("--filter-markdown", action="store_true", default=True,
                   help="朗读前去除 Markdown（默认开启）")
    t.set_defaults(func=cmd_tts)

    a = sub.add_parser("asr", help="语音识别：音频文件 -> 文字")
    a.add_argument("--audio", required=True, help="音频文件（16位 PCM WAV 或 Ogg Opus）")
    a.add_argument("--verbose", action="store_true", help="打印时长和 request_id")
    a.set_defaults(func=cmd_asr)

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
