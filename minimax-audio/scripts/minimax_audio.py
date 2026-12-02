#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MiniMax 海螺语音能力统一客户端（纯标准库，零依赖）

覆盖 6 个能力：
  tts      同步语音合成（POST /v1/t2a_v2，音频 hex 编码）
  asr      语音识别（POST /v1/speech_to_text，multipart 上传，支持说话人分离/字幕）
  clone    声音克隆（上传样本 + 克隆两步，POST /v1/voice_clone）
  design   音色设计（POST /v1/voice_design，文字描述生成音色）
  voices   音色列表（POST /v1/get_voice，免费，含系统/克隆/设计音色）
  upload   上传文件（POST /v1/files/upload，免费，克隆前置）

鉴权优先级（显式预置优先，避免环境变量污染）：
  1) --api-key 参数
  2) scripts/config.json 的 {"api_key": "..."}
  3) 环境变量 MINIMAX_API_KEY

Base URL 固定国内版 api.minimax.cn（国际版 api.minimax.io 需另一套 key）。
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
import uuid

BASE = "https://api.minimax.cn/v1"

# 常用系统音色（完整列表用 voices 命令在线拉取）
COMMON_VOICES = [
    "male-qn-qingse", "male-qn-jingying", "male-qn-badao", "male-qn-daxuesheng",
    "female-shaonv", "female-yujie", "female-chengshu", "female-tianmei",
    "presenter_male", "presenter_female", "audiobook_male_1", "audiobook_female_1",
]

MODELS = ["speech-2.8-hd", "speech-2.8-turbo", "speech-2.6-hd", "speech-2.6-turbo",
          "speech-02-hd", "speech-02-turbo", "speech-01-hd", "speech-01-turbo"]
ASR_FORMATS = ["json", "verbose_json", "srt", "vtt"]
LANG_BOOST = ["Chinese", "Chinese,Yue", "English", "Japanese", "Korean", "auto"]


def fail(msg):
    print("[错误] " + str(msg), file=sys.stderr)
    sys.exit(1)


def get_api_key(cli_key=None):
    if cli_key:
        return cli_key
    cfg = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
    if os.path.exists(cfg):
        try:
            with open(cfg, encoding="utf-8") as f:
                data = json.load(f)
            k = data.get("api_key", "")
            if k and not k.startswith("YOUR_"):
                return k
        except Exception:
            pass
    env = os.environ.get("MINIMAX_API_KEY", "").strip()
    if env:
        return env
    fail("未找到 API Key：用 --api-key / scripts/config.json / 环境变量 MINIMAX_API_KEY 提供")


def check_resp(d):
    """检查 MiniMax base_resp，余额不足给友好提示。"""
    br = d.get("base_resp", {}) if isinstance(d, dict) else {}
    code = br.get("status_code", 0)
    msg = br.get("status_msg", "")
    if code == 1008:
        fail("API Key 余额不足（1008 insufficient balance）——key 有效，请到 MiniMax 控制台充值或购买资源包后重试")
    if code == 2061:
        fail("当前 Key 的套餐不支持该能力（2061 token plan not support）——声音克隆/音色设计等能力通常不含在 token plan 套餐内，请换用按次计费的 Key 或在 MiniMax 控制台开通对应能力")
    if code != 0:
        fail("业务错误 %s: %s" % (code, msg))
    return d


def post_json(api_key, path, body, timeout=240):
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:1200]
        fail("HTTP %d: %s" % (e.code, detail))


def post_multipart(api_key, path, fields, file_field, file_path, extra_headers=None,
                   timeout=300, want_json=True):
    """纯标准库 multipart/form-data 上传。"""
    boundary = "----minimax" + uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(("--" + boundary + "\r\n").encode())
        parts.append(('Content-Disposition: form-data; name="%s"\r\n\r\n' % k).encode())
        parts.append((str(v) + "\r\n").encode())
    filename = os.path.basename(file_path)
    with open(file_path, "rb") as f:
        filedata = f.read()
    parts.append(("--" + boundary + "\r\n").encode())
    parts.append(('Content-Disposition: form-data; name="%s"; filename="%s"\r\n'
                  % (file_field, filename)).encode())
    parts.append(b"Content-Type: application/octet-stream\r\n\r\n")
    parts.append(filedata + b"\r\n")
    parts.append(("--" + boundary + "--\r\n").encode())
    body = b"".join(parts)
    headers = {"Authorization": "Bearer " + api_key,
               "Content-Type": "multipart/form-data; boundary=" + boundary}
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(BASE + path, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:1200]
        if "insufficient_balance" in detail:
            fail("API Key 余额不足（HTTP %d）——key 有效，请充值后重试" % e.code)
        fail("HTTP %d: %s" % (e.code, detail))
    if want_json:
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            fail("期望 JSON 但解析失败: " + raw[:500].decode("utf-8", "replace"))
    return raw


def http_error_aware(d):
    """STT 用 OpenAI 风格错误体：{"type":"error","error":{...}}。"""
    if isinstance(d, dict) and d.get("type") == "error":
        err = d.get("error", {})
        etype = err.get("type", "")
        msg = err.get("message", "")
        if etype == "insufficient_balance_error":
            fail("API Key 余额不足（402）——key 有效，请充值后重试")
        fail("API 错误 %s: %s" % (etype, msg))
    return d


# ---------------- 命令实现 ----------------
def cmd_tts(args):
    key = get_api_key(args.api_key)
    body = {
        "model": args.model,
        "text": args.text,
        "stream": False,
        "voice_setting": {
            "voice_id": args.voice,
            "speed": args.speed,
            "vol": args.vol,
            "pitch": args.pitch,
        },
        "audio_setting": {
            "format": args.format,
            "sample_rate": args.sr,
            "bitrate": 128000,
            "channel": 1,
        },
        "output_format": "hex",
    }
    if args.emotion:
        body["voice_setting"]["emotion"] = args.emotion
    if args.language_boost:
        body["language_boost"] = args.language_boost
    d = post_json(key, "/t2a_v2", body, timeout=300)
    check_resp(d)
    audio_hex = d.get("data", {}).get("audio", "")
    if not audio_hex:
        fail("响应中无音频数据: " + json.dumps(d, ensure_ascii=False)[:400])
    raw = bytes.fromhex(audio_hex)
    out = args.output or ("minimax_tts." + args.format)
    with open(out, "wb") as f:
        f.write(raw)
    info = d.get("extra_info", {})
    print("[TTS] 模型=%s 音色=%s 格式=%s -> %s (%d bytes)" %
          (args.model, args.voice, args.format, out, len(raw)))
    print("[信息] 计费字符=%s 音频时长=%sms" %
          (info.get("usage_characters", "?"), info.get("audio_length", "?")))


def cmd_asr(args):
    key = get_api_key(args.api_key)
    fields = {"model": args.model}
    if args.response_format != "json":
        fields["response_format"] = args.response_format
    if args.stream:
        fields["stream"] = "true"
    headers = {}
    if args.language:
        headers["language"] = args.language
    d = post_multipart(key, "/speech_to_text", fields, "file", args.audio,
                       extra_headers=headers, timeout=300, want_json=not args.stream)
    if args.stream:
        # SSE 流式：逐行解析 data: {...}，拼接 delta
        print(d.decode("utf-8", "replace"))
        return
    http_error_aware(d)
    fmt = args.response_format
    if fmt in ("srt", "vtt"):
        text = d.decode("utf-8", "replace") if isinstance(d, bytes) else str(d)
        out = args.output or ("subtitle." + fmt)
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
        print("[ASR] 字幕(%s) -> %s" % (fmt, out))
        return
    # json / verbose_json
    text = d.get("text", "")
    if fmt == "verbose_json":
        segs = d.get("segments", [])
        print("[ASR] 说话人=%s 时长=%ss 共 %d 段" %
              (d.get("n_speakers", "?"), d.get("duration", "?"), len(segs)))
        for seg in segs:
            print("  [%s] %.2f-%.2f %s" %
                  (seg.get("speaker", "?"), seg.get("start", 0), seg.get("end", 0), seg.get("text", "")))
        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=2)
            print("  完整结果 -> %s" % args.output)
    else:
        print(text)
        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(text)


def cmd_upload(args):
    key = get_api_key(args.api_key)
    d = post_multipart(key, "/files/upload", {"purpose": args.purpose}, "file", args.file)
    check_resp(d)
    f = d.get("file", {})
    print("[上传完成] file_id=%s bytes=%s purpose=%s" %
          (f.get("file_id"), f.get("bytes"), f.get("purpose")))


def cmd_clone(args):
    key = get_api_key(args.api_key)
    print("[1/2] 上传克隆样本...")
    up = post_multipart(key, "/files/upload", {"purpose": "voice_clone"}, "file", args.sample)
    check_resp(up)
    fid = up["file"]["file_id"]
    print("    file_id=%s" % fid)
    body = {
        "file_id": fid,
        "voice_id": args.voice_id,
        "model": args.model,
        "accuracy": args.accuracy,
        "need_noise_reduction": args.noise_reduction,
        "need_volume_normalization": args.volume_norm,
    }
    if args.preview_text:
        body["text"] = args.preview_text
    if args.prompt_audio:
        pp = post_multipart(key, "/files/upload", {"purpose": "prompt_audio"},
                            "file", args.prompt_audio)
        check_resp(pp)
        body["clone_prompt"] = {
            "prompt_audio": pp["file"]["file_id"],
            "prompt_text": args.prompt_text or "",
        }
        print("    风格音频 file_id=%s" % pp["file"]["file_id"])
    print("[2/2] 执行音色克隆...")
    d = post_json(key, "/voice_clone", body, timeout=300)
    check_resp(d)
    print("[完成] voice_id=%s" % args.voice_id)
    if d.get("demo_audio"):
        print("        试听: %s" % str(d["demo_audio"])[:120])
    print("[提示] 用此音色合成: tts --voice %s --text \"...\"" % args.voice_id)


def cmd_design(args):
    key = get_api_key(args.api_key)
    body = {"prompt": args.prompt, "preview_text": args.preview_text}
    if args.voice_id:
        body["voice_id"] = args.voice_id
    d = post_json(key, "/voice_design", body, timeout=300)
    check_resp(d)
    vid = d.get("voice_id", "")
    print("[完成] voice_id=%s" % vid)
    trial = d.get("trial_audio", "")
    if trial:
        # trial_audio 是 hex 编码，若给了 output 则解码存文件
        if args.output:
            try:
                with open(args.output, "wb") as f:
                    f.write(bytes.fromhex(trial))
                print("[试听音频] -> %s" % args.output)
            except Exception:
                print("[试听音频] %s" % str(trial)[:120])
        else:
            print("[试听音频] (hex，%d 字符，用 --output 存文件)" % len(trial))
    if vid:
        print("[提示] 用此音色合成: tts --voice %s --text \"...\"" % vid)


def cmd_voices(args):
    key = get_api_key(args.api_key)
    d = post_json(key, "/get_voice", {"voice_type": args.voice_type}, timeout=60)
    check_resp(d)
    total = 0
    for group, label in [("system_voice", "系统音色"), ("voice_cloning", "克隆音色"),
                         ("voice_generation", "设计音色")]:
        items = d.get(group) or []
        if args.search:
            kw = args.search.lower()
            items = [v for v in items if kw in str(v.get("voice_id", "")).lower()
                     or kw in str(v.get("voice_name", "")).lower()]
        if not items:
            continue
        print("\n%s（%d 个）：" % (label, len(items)))
        for v in items:
            name = v.get("voice_name", "")
            desc = v.get("description", [])
            dstr = (desc[0] if isinstance(desc, list) and desc else "") if desc else ""
            print("  %-50s %s" % (v.get("voice_id", ""), name + (" | " + dstr if dstr else "")))
        total += len(items)
    if total == 0:
        print("未找到音色（搜索: %s）" % args.search if args.search else "无音色")
    else:
        print("\n共 %d 个音色" % total)


def build_parser():
    p = argparse.ArgumentParser(
        description="MiniMax 海螺语音能力客户端（tts/asr/clone/design/voices/upload）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="鉴权：--api-key > scripts/config.json > 环境变量 MINIMAX_API_KEY\n"
               "注意：生成/识别类接口按量计费，key 需有余额；voices/upload 免费。",
    )
    p.add_argument("--api-key", help="API Key（优先于配置和环境变量）")
    sub = p.add_subparsers(dest="cmd", required=True)

    t = sub.add_parser("tts", help="同步语音合成")
    t.add_argument("--text", required=True, help="待合成文本（<10000 字符）")
    t.add_argument("--voice", default="male-qn-qingse", help="音色 ID（默认 male-qn-qingse）")
    t.add_argument("--model", default="speech-2.8-hd", choices=MODELS, help="模型（默认 speech-2.8-hd）")
    t.add_argument("--format", default="mp3", choices=["mp3", "wav", "flac"], help="输出格式（默认 mp3）")
    t.add_argument("--sr", type=int, default=32000, help="采样率（默认 32000）")
    t.add_argument("--speed", type=float, default=1.0, help="语速 0.5-2（默认 1）")
    t.add_argument("--vol", type=float, default=1.0, help="音量 0-2（默认 1）")
    t.add_argument("--pitch", type=int, default=0, help="音高 -12~12（默认 0）")
    t.add_argument("--emotion", help="情绪（happy/sad/angry/surprised/neutral 等）")
    t.add_argument("--language-boost", choices=LANG_BOOST, help="语种增强")
    t.add_argument("--output", help="输出文件路径")
    t.set_defaults(func=cmd_tts)

    a = sub.add_parser("asr", help="语音识别（支持说话人分离/字幕）")
    a.add_argument("--audio", required=True, help="音频文件（wav/mp3/flac/m4a/aac/opus/ogg）")
    a.add_argument("--model", default="asr-1.0", help="模型（默认 asr-1.0）")
    a.add_argument("--language", help="语种提示（如 zh/yue/en/ja/ko）")
    a.add_argument("--response-format", default="json", choices=ASR_FORMATS,
                   help="json/verbose_json(说话人分离)/srt/vtt（默认 json）")
    a.add_argument("--stream", action="store_true", help="流式识别（SSE）")
    a.add_argument("--output", help="结果输出路径")
    a.set_defaults(func=cmd_asr)

    c = sub.add_parser("clone", help="声音克隆（上传样本+克隆两步）")
    c.add_argument("--sample", required=True, help="参考音频（mp3/m4a/wav，10秒-5分钟，<20MB）")
    c.add_argument("--voice-id", required=True, help="自定义音色 ID（≥8 字符）")
    c.add_argument("--model", default="speech-2.8-hd", choices=MODELS, help="模型")
    c.add_argument("--preview-text", help="试听文本")
    c.add_argument("--prompt-audio", help="风格参考音频（<8秒）")
    c.add_argument("--prompt-text", help="风格参考音频对应文本")
    c.add_argument("--accuracy", type=float, default=0.7, help="相似度 0-1（默认 0.7）")
    c.add_argument("--noise-reduction", action="store_true", help="降噪")
    c.add_argument("--volume-norm", action="store_true", help="音量归一化")
    c.set_defaults(func=cmd_clone)

    d = sub.add_parser("design", help="音色设计（文字描述生成音色）")
    d.add_argument("--prompt", required=True, help="音色描述")
    d.add_argument("--preview-text", required=True, help="试听文本（1-500 字符）")
    d.add_argument("--voice-id", help="自定义音色 ID")
    d.add_argument("--output", help="试听音频输出路径（hex 解码）")
    d.set_defaults(func=cmd_design)

    v = sub.add_parser("voices", help="音色列表（免费）")
    v.add_argument("--voice-type", default="all", choices=["all", "system", "voice_cloning", "voice_generation"],
                   help="音色类型（默认 all）")
    v.add_argument("--search", help="搜索音色 ID 或名称")
    v.set_defaults(func=cmd_voices)

    u = sub.add_parser("upload", help="上传文件（免费，克隆前置）")
    u.add_argument("--file", required=True, help="文件路径")
    u.add_argument("--purpose", default="voice_clone",
                   choices=["voice_clone", "prompt_audio", "t2a_async_input", "a2t_async_input", "ocr_async_input"],
                   help="用途（默认 voice_clone）")
    u.set_defaults(func=cmd_upload)
    return p


def main():
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except KeyboardInterrupt:
        fail("已中断")
    except Exception as e:
        fail("%s: %s" % (type(e).__name__, e))


if __name__ == "__main__":
    main()
