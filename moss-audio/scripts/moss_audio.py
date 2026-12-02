#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
模思 MOSS 音频能力统一客户端（TTS / 音色列表 / 音色克隆 / 音色设计 / 转写 ASR / 多人对话）

仅用 Python 标准库，无需 pip install。Bearer Token 鉴权。

鉴权优先级：
  1) --api-key 参数
  2) 本脚本同级目录 config.json 的 {"api_key": "..."}
  3) 环境变量 MOSS_API_KEY

用法示例：
  python moss_audio.py voices
  python moss_audio.py tts --text "你好" --voice-id <ID> --output out.mp3
  python moss_audio.py clone --sample voice.wav --name "我的音色"
  python moss_audio.py design --text "欢迎收听" --instruction "温柔低沉的男声" --output d.mp3
  python moss_audio.py asr --audio speech.mp3
  python moss_audio.py dialogue --segments segs.json --voice-a <ID> --voice-b <ID> --output dlg.mp3
"""

import argparse
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

ORIGIN = "https://api.mosi.cn"
API = ORIGIN + "/v1"

MODELS = {
    "tts": "moss-tts-2.0-flash-preview",
    "design": "moss-voice-generator-1.0",
    "asr": "moss-transcribe-diarize-pro",
    "dialogue": "moss-ttsd-1.0",
}
FORMATS = ["mp3", "wav", "pcm", "flac", "ogg", "opus", "aac", "m4a"]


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
    env = os.environ.get("MOSS_API_KEY", "").strip()
    if env:
        return env
    fail("未找到 API Key：用 --api-key / scripts/config.json / 环境变量 MOSS_API_KEY 提供")


def auth_headers(api_key, extra=None):
    h = {"Authorization": f"Bearer {api_key}"}
    if extra:
        h.update(extra)
    return h


def request(api_key, url, body=None, headers=None, timeout=180, method=None, want_json=False):
    """发请求并立即读取响应体。返回 dict（JSON）或 bytes（二进制）。"""
    data = None
    hdrs = auth_headers(api_key, headers or {})
    if isinstance(body, bytes):
        data = body  # multipart 等已编码好的原始 body
    elif body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method or ("POST" if body is not None else "GET"))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            ctype = resp.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:1200]
        fail(f"HTTP {e.code}：{detail}")
    if want_json or "json" in ctype:
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            fail("期望 JSON 但解析失败：" + raw[:500].decode("utf-8", "replace"))
    return raw


def save_audio(raw, path):
    p = Path(path).expanduser()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(raw)
    kind = "MP3" if raw[:3] == b"ID3" or raw[:2] in (b"\xff\xfb", b"\xff\xf3") else ("WAV" if raw[:4] == b"RIFF" else "音频")
    print(f"✅ 音频已保存：{p.resolve()}（{len(raw)} 字节，{kind}）")


def build_multipart(fields, file_field, file_path):
    """手写 multipart/form-data。fields: dict[str,str]"""
    boundary = "----moss" + uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode("utf-8")
        )
    p = Path(file_path).expanduser()
    if not p.exists():
        fail(f"文件不存在：{p}")
    mime = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
    parts.append(
        (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{file_field}\"; "
         f"filename=\"{p.name}\"\r\nContent-Type: {mime}\r\n\r\n").encode("utf-8")
    )
    parts.append(p.read_bytes())
    parts.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


# ------------------------------------------------------------------ TTS
def cmd_tts(args):
    api_key = get_api_key(args.api_key)
    body = {
        "model": args.model,
        "input": args.text,
        "voice_id": args.voice_id,
        "response_format": args.format,
    }
    if args.language:
        body["language"] = args.language
    print(f"[TTS] 音色={args.voice_id} 文本={args.text[:40]}...")
    raw = request(api_key, f"{API}/audio/speech", body=body, timeout=240)
    if isinstance(raw, dict):  # url 交付
        print("返回 JSON:", json.dumps(raw, ensure_ascii=False)[:600])
        return
    save_audio(raw, args.output)


# ------------------------------------------------------------------ 音色列表
def cmd_voices(args):
    api_key = get_api_key(args.api_key)
    url = f"{API}/audio/voices?limit={args.limit}"
    data = request(api_key, url, timeout=60, want_json=True)
    voices = data.get("data", [])
    print(f"{'Voice ID':<40}{'名称'}")
    print("-" * 70)
    for v in voices:
        print(f"{v.get('id',''):<40}{v.get('name','')}")
    print(f"\n共 {len(voices)} 个音色" + ("（还有更多，可加大 --limit）" if data.get("has_more") else ""))


# ------------------------------------------------------------------ 音色克隆
def cmd_clone(args):
    api_key = get_api_key(args.api_key)
    fields = {}
    if args.name:
        fields["name"] = args.name
    body, ctype = build_multipart(fields, "audio_sample", args.sample)
    print(f"[音色克隆] 样本={args.sample}")
    data = request(api_key, f"{API}/audio/voices", body=body,
                   headers={"Content-Type": ctype}, timeout=240, method="POST", want_json=True)
    print("\n--- 新音色 ---")
    print(json.dumps(data, ensure_ascii=False, indent=2))
    if data.get("id"):
        print(f"\n✅ 音色已创建，voice_id = {data['id']}（可用 tts --voice-id 调用）")


# ------------------------------------------------------------------ 音色设计
def cmd_design(args):
    api_key = get_api_key(args.api_key)
    body = {
        "model": args.model,
        "input": args.text,
        "instruction": args.instruction,
        "response_format": args.format,
    }
    if args.create_voice:
        body["delivery_method"] = "url"
        body["create_voice"] = True
    print(f"[音色设计] 描述={args.instruction[:40]}...")
    raw = request(api_key, f"{API}/audio/voice/generations", body=body, timeout=240)
    if isinstance(raw, dict):
        print(json.dumps(raw, ensure_ascii=False, indent=2))
        if raw.get("voice_id"):
            print(f"\n✅ 音色已创建，voice_id = {raw['voice_id']}")
        return
    save_audio(raw, args.output)


# ------------------------------------------------------------------ ASR 转写
def cmd_asr(args):
    api_key = get_api_key(args.api_key)
    fields = {"model": args.model, "response_format": args.response_format}
    if args.diarize:
        fields["diarize"] = "true"
    body, ctype = build_multipart(fields, "file", args.audio)
    print(f"[转写] 文件={args.audio}")
    data = request(api_key, f"{API}/audio/transcriptions", body=body,
                   headers={"Content-Type": ctype}, timeout=300, method="POST", want_json=True)
    if isinstance(data, dict) and "text" in data:
        print("\n--- 转写结果 ---\n" + data["text"])
    else:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    if args.output and isinstance(data, dict) and "text" in data:
        p = Path(args.output).expanduser()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(data["text"], encoding="utf-8")
        print(f"\n文本已保存：{p.resolve()}")


# ------------------------------------------------------------------ 多人对话
def cmd_dialogue(args):
    api_key = get_api_key(args.api_key)
    if args.segments:
        segs = json.loads(Path(args.segments).expanduser().read_text(encoding="utf-8"))
    else:
        if not args.text_a or not args.text_b:
            fail("多人对话需 --segments JSON 文件，或同时给 --text-a / --text-b")
        segs = [
            {"speaker": "a", "text": args.text_a},
            {"speaker": "b", "text": args.text_b},
        ]
    body = {
        "model": args.model,
        "speakers": [
            {"id": "a", "voice_id": args.voice_a},
            {"id": "b", "voice_id": args.voice_b},
        ],
        "segments": segs,
        "response_format": args.format,
    }
    print(f"[多人对话] {len(segs)} 段台词")
    if args.voice_a == args.voice_b:
        print("提示：两个说话人用了相同音色，建议 --voice-a / --voice-b 用不同 voice_id 以获得对话效果。")
    raw = request(api_key, f"{API}/audio/speech/speakers", body=body,
                  headers={"Platform": "moss-platform"}, timeout=300)
    if isinstance(raw, dict):
        print(json.dumps(raw, ensure_ascii=False, indent=2))
        return
    save_audio(raw, args.output)


def build_parser():
    p = argparse.ArgumentParser(description="模思 MOSS 音频统一客户端（TTS/音色/克隆/设计/转写/多人对话）")
    p.add_argument("--api-key", help="MOSS API Key（也可 config.json 或 MOSS_API_KEY）")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("tts", help="单人语音合成（文本 + voice_id → 音频）")
    s.add_argument("--text", required=True, help="要合成的文字")
    s.add_argument("--voice-id", required=True, help="音色 ID（用 voices 查）")
    s.add_argument("--model", default=MODELS["tts"], help="TTS 模型 ID")
    s.add_argument("--format", default="mp3", choices=FORMATS)
    s.add_argument("--language", help="发音语言全称（Chinese/English），仅部分模型支持")
    s.add_argument("--output", default="moss_tts.mp3")
    s.set_defaults(func=cmd_tts)

    s = sub.add_parser("voices", help="列出账号可用音色")
    s.add_argument("--limit", type=int, default=100, help="返回数量，最大 150")
    s.set_defaults(func=cmd_voices)

    s = sub.add_parser("clone", help="音色克隆（上传音频样本创建可复用音色）")
    s.add_argument("--sample", required=True, help="参考音频 wav/mp3/m4a/flac，≤10MB，≤30秒")
    s.add_argument("--name", help="音色名称")
    s.set_defaults(func=cmd_clone)

    s = sub.add_parser("design", help="音色设计（文字描述生成音色/语音）")
    s.add_argument("--text", required=True, help="要生成的语音文本")
    s.add_argument("--instruction", required=True, help="声音描述（风格/年龄/情绪/语速）")
    s.add_argument("--model", default=MODELS["design"])
    s.add_argument("--format", default="mp3", choices=FORMATS)
    s.add_argument("--create-voice", action="store_true", help="同时创建可复用音色（返回 voice_id）")
    s.add_argument("--output", default="moss_design.mp3")
    s.set_defaults(func=cmd_design)

    s = sub.add_parser("asr", help="音频转写（音频 → 文本）")
    s.add_argument("--audio", required=True, help="音频/视频文件路径（≤512MB）")
    s.add_argument("--model", default=MODELS["asr"])
    s.add_argument("--response-format", default="json", choices=["json", "text", "verbose_json", "diarized_json"])
    s.add_argument("--diarize", action="store_true", help="说话人分离")
    s.add_argument("--output", help="文本保存路径")
    s.set_defaults(func=cmd_asr)

    s = sub.add_parser("dialogue", help="多人对话语音合成（双说话人 TTSD）")
    s.add_argument("--voice-a", required=True, help="说话人 A 的 voice_id")
    s.add_argument("--voice-b", required=True, help="说话人 B 的 voice_id")
    s.add_argument("--segments", help="对话 JSON 文件：[{\"speaker\":\"a\",\"text\":\"...\"},...]")
    s.add_argument("--text-a", help="说话人 A 台词（与 --segments 二选一）")
    s.add_argument("--text-b", help="说话人 B 台词（与 --segments 二选一）")
    s.add_argument("--model", default=MODELS["dialogue"])
    s.add_argument("--format", default="mp3", choices=FORMATS)
    s.add_argument("--output", default="moss_dialogue.mp3")
    s.set_defaults(func=cmd_dialogue)

    return p


def main():
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
