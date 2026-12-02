#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
小米 MiMo 音频能力统一客户端（ASR / TTS 2.5 / 音色克隆 / 音色设计）

OpenAI 兼容接口，仅用 Python 标准库，无需 pip install。

鉴权优先级：
  1) --api-key 参数
  2) 本脚本同级目录 config.json 的 {"api_key": "..."}
  3) 环境变量 MIMO_API_KEY
注：config.json 优先于环境变量，避免环境中残留的其它 key 干扰。

用法示例：
  python mimo_audio.py tts --text "你好" --voice 冰糖 --output out.wav
  python mimo_audio.py asr --audio speech.wav --lang zh
  python mimo_audio.py clone --sample voice.mp3 --text "用克隆的声音说话" --output clone.wav
  python mimo_audio.py design --prompt "低沉磁性的中年男声" --text "夜深了" --output design.wav
  python mimo_audio.py voices
"""

import argparse
import base64
import json
import os
import struct
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE_URL = "https://token-plan-cn.xiaomimimo.com/v1"
CHAT_URL = BASE_URL + "/chat/completions"

MODELS = {
    "tts": "mimo-v2.5-tts",
    "asr": "mimo-v2.5-asr",
    "clone": "mimo-v2.5-tts-voiceclone",
    "design": "mimo-v2.5-tts-voicedesign",
}

# 预置音色（中国集群默认 mimo_default = 冰糖）
VOICES = [
    ("mimo_default", "MiMo 默认", "随集群而定（中国集群=冰糖）", "中文"),
    ("冰糖", "冰糖", "预置精品", "中文"),
    ("茉莉", "茉莉", "预置精品", "中文"),
    ("苏打", "苏打", "预置精品", "中文"),
    ("白桦", "白桦", "预置精品", "中文"),
    ("Mia", "Mia", "预置精品", "英文"),
    ("Chloe", "Chloe", "预置精品", "英文"),
    ("Milo", "Milo", "预置精品", "英文"),
    ("Dean", "Dean", "预置精品", "英文"),
]

MIME = {
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
}


def fail(msg):
    print(f"[错误] {msg}", file=sys.stderr)
    sys.exit(1)


def get_api_key(cli_key=None):
    if cli_key:
        return cli_key
    cfg = Path(__file__).with_name("config.json")
    if cfg.exists():
        try:
            data = json.loads(cfg.read_text(encoding="utf-8"))
            if data.get("api_key") and not data["api_key"].startswith("YOUR_"):
                return data["api_key"]
        except Exception:
            pass
    env = os.environ.get("MIMO_API_KEY", "").strip()
    if env:
        return env
    fail("未找到 API Key：用 --api-key / scripts/config.json / 环境变量 MIMO_API_KEY 提供")


def post_json(body, api_key, timeout=180):
    req = urllib.request.Request(
        CHAT_URL,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:1200]
        fail(f"HTTP {e.code}：{detail}")
    except Exception as e:
        fail(f"请求失败：{e}")


def save_wav(raw, path):
    """写入 wav 字节。若不是标准 wav（如 PCM），补 44 字节头。"""
    p = Path(path).expanduser()
    p.parent.mkdir(parents=True, exist_ok=True)
    if raw[:4] != b"RIFF":
        # 视为 24kHz mono 16bit PCM，补 WAV 头
        data_size = len(raw)
        header = b"RIFF" + struct.pack("<I", 36 + data_size) + b"WAVE"
        header += b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, 24000, 48000, 2, 16)
        header += b"data" + struct.pack("<I", data_size)
        raw = header + raw
    p.write_bytes(raw)
    print(f"✅ 音频已保存：{p.resolve()}（{len(raw)} 字节）")


def audio_data_url(path):
    p = Path(path).expanduser()
    if not p.exists():
        fail(f"音频文件不存在：{p}")
    mime = MIME.get(p.suffix.lower(), "audio/wav")
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def extract_audio(resp):
    try:
        return base64.b64decode(resp["choices"][0]["message"]["audio"]["data"])
    except Exception:
        fail("响应中未找到音频数据，原始响应：" + json.dumps(resp, ensure_ascii=False)[:600])


# ------------------------------------------------------------------ TTS
def cmd_tts(args):
    api_key = get_api_key(args.api_key)
    body = {
        "model": MODELS["tts"],
        "messages": [
            {"role": "user", "content": args.style or ""},
            {"role": "assistant", "content": args.text},
        ],
        "audio": {"format": args.format, "voice": args.voice},
    }
    print(f"[TTS] 音色={args.voice} 文本={args.text[:40]}...")
    resp = post_json(body, api_key)
    save_wav(extract_audio(resp), args.output)


# ------------------------------------------------------------------ ASR
def cmd_asr(args):
    api_key = get_api_key(args.api_key)
    body = {
        "model": MODELS["asr"],
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "input_audio", "input_audio": {"data": audio_data_url(args.audio)}}
                ],
            }
        ],
        "asr_options": {"language": args.lang},
    }
    print(f"[ASR] 文件={args.audio} 语种={args.lang}")
    resp = post_json(body, api_key, timeout=180)
    try:
        text = resp["choices"][0]["message"]["content"]
        print("\n--- 识别结果 ---\n" + text)
    except Exception:
        print(json.dumps(resp, ensure_ascii=False, indent=2))
    if args.output:
        p = Path(args.output).expanduser()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        print(f"\n文本已保存：{p.resolve()}")


# ------------------------------------------------------------------ 音色克隆
def cmd_clone(args):
    api_key = get_api_key(args.api_key)
    body = {
        "model": MODELS["clone"],
        "messages": [
            {"role": "user", "content": args.style or ""},
            {"role": "assistant", "content": args.text},
        ],
        "audio": {"format": args.format, "voice": audio_data_url(args.sample)},
    }
    print(f"[音色克隆] 样本={args.sample} 文本={args.text[:40]}...")
    resp = post_json(body, api_key, timeout=240)
    save_wav(extract_audio(resp), args.output)


# ------------------------------------------------------------------ 音色设计
def cmd_design(args):
    api_key = get_api_key(args.api_key)
    audio = {"format": args.format}
    if args.optimize:
        audio["optimize_text_preview"] = True
    body = {
        "model": MODELS["design"],
        "messages": [
            {"role": "user", "content": args.prompt},
            {"role": "assistant", "content": args.text or ""},
        ],
        "audio": audio,
    }
    print(f"[音色设计] 描述={args.prompt[:40]}...")
    resp = post_json(body, api_key, timeout=240)
    save_wav(extract_audio(resp), args.output)


# ------------------------------------------------------------------ 音色列表
def cmd_voices(args):
    print(f"{'Voice ID':<14}{'名称':<10}{'说明':<28}{'语种'}")
    print("-" * 62)
    for vid, name, desc, lang in VOICES:
        print(f"{vid:<14}{name:<10}{desc:<28}{lang}")
    print(f"\n共 {len(VOICES)} 个预置音色。")
    print("音色克隆/设计不在此列：克隆传 --sample 音频样本，设计传 --prompt 描述。")


def build_parser():
    p = argparse.ArgumentParser(
        description="小米 MiMo 音频统一客户端（ASR / TTS 2.5 / 音色克隆 / 音色设计）"
    )
    p.add_argument("--api-key", help="MiMo API Key（也可设 MIMO_API_KEY 或写 config.json）")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("tts", help="TTS 2.5 预置音色语音合成")
    s.add_argument("--text", required=True, help="要合成的文字")
    s.add_argument("--voice", default="mimo_default", help="音色 ID（默认 mimo_default）")
    s.add_argument("--style", help="风格指令（自然语言，如'温柔甜美地'）")
    s.add_argument("--format", default="wav", choices=["wav", "pcm16"])
    s.add_argument("--output", default="mimo_tts.wav", help="输出音频路径")
    s.set_defaults(func=cmd_tts)

    s = sub.add_parser("asr", help="语音识别（wav/mp3 → 文本）")
    s.add_argument("--audio", required=True, help="音频文件路径（wav/mp3）")
    s.add_argument("--lang", default="auto", choices=["auto", "zh", "en"], help="语种")
    s.add_argument("--output", help="识别文本保存路径（可选）")
    s.set_defaults(func=cmd_asr)

    s = sub.add_parser("clone", help="音色克隆（音频样本 + 文本 → 合成）")
    s.add_argument("--sample", required=True, help="参考音色样本（wav/mp3，≤10MB）")
    s.add_argument("--text", required=True, help="用克隆音色朗读的文字")
    s.add_argument("--style", help="风格指令（可选）")
    s.add_argument("--format", default="wav", choices=["wav", "pcm16"])
    s.add_argument("--output", default="mimo_clone.wav", help="输出音频路径")
    s.set_defaults(func=cmd_clone)

    s = sub.add_parser("design", help="音色设计（文字描述 → 定制音色合成）")
    s.add_argument("--prompt", required=True, help="音色描述（如'低沉磁性的中年男声'）")
    s.add_argument("--text", help="朗读文字（不传则配合 --optimize 自动润色）")
    s.add_argument("--optimize", action="store_true", help="智能润色文本预览")
    s.add_argument("--format", default="wav", choices=["wav", "pcm16"])
    s.add_argument("--output", default="mimo_design.wav", help="输出音频路径")
    s.set_defaults(func=cmd_design)

    s = sub.add_parser("voices", help="列出预置音色")
    s.set_defaults(func=cmd_voices)

    return p


def main():
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
