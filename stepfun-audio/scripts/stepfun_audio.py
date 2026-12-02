#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
stepfun_audio.py — 阶跃星辰 StepFun 语音能力统一客户端（零依赖，纯标准库）

覆盖 4 个能力：
  tts      语音合成（POST /v1/audio/speech，音色丰富，支持情感/风格标签）
  asr      语音识别（POST /v1/audio/transcriptions）
  clone    音色复刻（先上传文件拿 file_id，再 POST /v1/audio/voices）
  voices   官方音色清单（内置）

鉴权优先级：--api-key > scripts/config.json > 环境变量 STEPFUN_API_KEY
"""

import argparse
import json
import os
import sys
import urllib.request
import urllib.error
import uuid
from pathlib import Path

API = "https://api.stepfun.com/v1"

VOICES = """轻熟女声 qingshunvsheng | 甜润女声 tianrunnvsheng | 清隽女声 qingjuannvsheng
小跃 xiaoyue | 气质温婉 elegantgentle-female | 活力轻快 livelybreezy-female
自信男声 zixinnansheng | 温柔熟女 wenroushunv | 经典女声 jingdiannvsheng
甜美女声 tianmeinvsheng | 银河精灵 yinhejingling | 清纯少女 qingchunshaonv
温和小宇 dushexiaoyu | 温柔男声 wenrounansheng | 温柔公子 wenrougongzi
奶声团子 naishengtuanzi | 文秀小哲 wenxiuxiaozhe | 沉稳小砚 chenwenxiaoyan
软萌仔仔 ruanmengzaizai | 朝气小多 zhaoqixiaoduo | 播音男声 boyinnansheng
机灵少女 jilingshaonv | 邻家妹妹 linjiameimei | 软萌女声 ruanmengnvsheng
元气少女 yuanqishaonv | 冷艳御姐 lengyanyujie | 亲切女声 qinqienvsheng
温柔女声 wenrounvsheng | 优雅女声 youyanvsheng | 磁性男声 cixingnansheng
正派青年 zhengpaiqingnian | 青年大学生 qingniandaxuesheng | 儒雅男士 ruyananshi
深沉男音 shenchennanyin | 元气男声 yuanqinansheng | 知性姐姐 zhixingjiejie
爽快姐姐 shuangkuaijiejie | 田菲菲 tianfeifei | 小鱼儿 xiaoyuer | 苏烬言 sujinyan
Lisa | Nick | Jake | Dacey | Ethan | Edward | Emily | Kaye | Matthew | Alfie"""

EMOTIONS = "高兴/非常高兴/悲伤/生气/非常生气/撒娇/恐惧/惊讶/兴奋/钦佩/困惑"
STYLES = "慢速/极慢/快速/极快/冷漠/尴尬/沮丧/骄傲/温柔/甜美/豪爽/严肃/傲慢/老年/吼叫/阴阳怪气/磕巴"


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
    v = os.environ.get("STEPFUN_API_KEY", "").strip()
    if v:
        return v
    fail("未找到 API Key：用 --api-key / scripts/config.json / 环境变量 STEPFUN_API_KEY 提供")


def post_json(key, url, body, timeout=180, want_json=False):
    req = urllib.request.Request(url, data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            ctype = r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        fail("HTTP %d：%s" % (e.code, e.read().decode("utf-8", "replace")[:1000]))
    if want_json:
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            fail("期望 JSON 但解析失败：" + raw[:400].decode("utf-8", "replace"))
    return raw, ctype


def multipart_upload(key, url, fields, file_field, file_path, timeout=180):
    f = Path(file_path)
    if not f.exists():
        fail("文件不存在：" + str(f))
    b = "----sf" + uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n" % (b, k, v)).encode())
    ext = f.suffix.lower().lstrip(".")
    mime = "audio/mpeg" if ext == "mp3" else ("audio/wav" if ext == "wav" else "application/octet-stream")
    parts.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"; filename=\"%s\"\r\nContent-Type: %s\r\n\r\n" % (b, file_field, f.name, mime)).encode())
    parts.append(f.read_bytes())
    parts.append(("\r\n--%s--\r\n" % b).encode())
    req = urllib.request.Request(url, data=b"".join(parts),
        headers={"Authorization": "Bearer " + key, "Content-Type": "multipart/form-data; boundary=" + b}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        fail("HTTP %d：%s" % (e.code, e.read().decode("utf-8", "replace")[:1000]))


# ---------------- tts ----------------
def cmd_tts(args):
    key = get_api_key(args.api_key)
    body = {"model": args.model, "input": args.text, "voice": args.voice,
            "response_format": args.format, "sample_rate": args.sample_rate}
    if args.speed != 1.0:
        body["speed"] = args.speed
    if args.volume != 1.0:
        body["volume"] = args.volume
    if args.instruction:
        body["instruction"] = args.instruction
    if args.emotion:
        body["voice_label"] = {"emotion": args.emotion}
    if args.style:
        body["voice_label"] = {"style": args.style}
    if args.language:
        body["voice_label"] = {"language": args.language}
    result, ctype = post_json(key, API + "/audio/speech", body, timeout=240)
    # return_url 模式返回 JSON，否则二进制
    if isinstance(result, dict) and "data" in result:
        url = result["data"].get("url")
        if not url:
            fail("TTS 返回 JSON 但无音频 URL：" + json.dumps(result, ensure_ascii=False)[:400])
        with urllib.request.urlopen(url, timeout=120) as r:
            raw = r.read()
        Path(args.output).write_bytes(raw)
        print("[TTS] %s / %s -> %s (%d bytes, URL下载)" % (args.model, args.voice, args.output, len(raw)))
    else:
        Path(args.output).write_bytes(result)
        print("[TTS] %s / %s -> %s (%d bytes)" % (args.model, args.voice, args.output, len(result)))


# ---------------- asr ----------------
def cmd_asr(args):
    key = get_api_key(args.api_key)
    d = multipart_upload(key, API + "/audio/transcriptions",
                         {"model": args.model}, "file", args.audio, timeout=180)
    text = d.get("text", "")
    if not text:
        fail("ASR 未返回文本：" + json.dumps(d, ensure_ascii=False)[:400])
    print(text)


# ---------------- clone ----------------
def cmd_clone(args):
    key = get_api_key(args.api_key)
    # 1) 上传文件
    up = multipart_upload(key, API + "/files", {"purpose": "storage"}, "file", args.sample, timeout=180)
    fid = up.get("id")
    if not fid:
        fail("上传文件未返回 file_id：" + json.dumps(up, ensure_ascii=False)[:400])
    print("[1/2] 已上传，file_id: " + fid)
    # 2) 复刻音色
    body = {"file_id": fid, "model": args.model}
    if args.text:
        body["text"] = args.text
    d = post_json(key, API + "/audio/voices", body, timeout=240, want_json=True)
    vid = d.get("id")
    if not vid:
        fail("[2/2] 复刻未返回音色 id：" + json.dumps(d, ensure_ascii=False)[:400])
    print("[2/2] 音色 voice_id: " + vid)
    print("之后用 tts --voice %s --model %s 合成" % (vid, args.model))


# ---------------- voices ----------------
def cmd_voices(args):
    print("阶跃星辰官方音色（voice ID）：\n")
    print(VOICES)
    print("\n情绪标签：" + EMOTIONS)
    print("风格标签：" + STYLES)
    print("\n复刻音色请用 clone 命令；模型：stepaudio-3-tts / stepaudio-2.5-tts / step-tts-2 / step-tts-mini")


def build_parser():
    p = argparse.ArgumentParser(description="阶跃星辰 StepFun 语音能力统一客户端（TTS/ASR/音色复刻/音色表）")
    p.add_argument("--api-key", help="API Key（优先级最高）")
    sub = p.add_subparsers(dest="cmd")

    t = sub.add_parser("tts", help="语音合成：文本 -> 音频")
    t.add_argument("--text", required=True, help="待合成文本（≤1000字符）")
    t.add_argument("--voice", default="cixingnansheng", help="音色 voice_id（见 voices）")
    t.add_argument("--model", default="step-tts-mini", help="模型（stepaudio-3-tts/stepaudio-2.5-tts/step-tts-2/step-tts-mini）")
    t.add_argument("--format", default="mp3", choices=["wav", "mp3", "flac", "opus", "pcm"], help="输出格式")
    t.add_argument("--sample-rate", type=int, default=24000, choices=[8000, 16000, 22050, 24000, 48000])
    t.add_argument("--speed", type=float, default=1.0, help="语速 0.5~2")
    t.add_argument("--volume", type=float, default=1.0, help="音量 0.1~2")
    t.add_argument("--instruction", help="全局自然语言指导（仅 stepaudio-2.5/3-tts 生效）")
    t.add_argument("--emotion", help="情绪标签（step-tts-2/mini，如 高兴）")
    t.add_argument("--style", help="风格标签（step-tts-2/mini，如 温柔）")
    t.add_argument("--language", help="语言标签（粤语/四川话/日语）")
    t.add_argument("--output", default="stepfun_tts.mp3", help="输出文件")
    t.set_defaults(func=cmd_tts)

    a = sub.add_parser("asr", help="语音识别：音频 -> 文字")
    a.add_argument("--audio", required=True, help="音频文件")
    a.add_argument("--model", default="step-asr", help="ASR 模型（step-asr / stepaudio-2.5-asr 等）")
    a.set_defaults(func=cmd_asr)

    c = sub.add_parser("clone", help="音色复刻：样本音频 -> voice_id（样本需 5~18 秒）")
    c.add_argument("--sample", required=True, help="样本音频（5~18秒 mp3/wav）")
    c.add_argument("--model", default="step-tts-mini", help="绑定模型")
    c.add_argument("--text", help="样本对应文本（不传则用系统 ASR 解析）")
    c.set_defaults(func=cmd_clone)

    v = sub.add_parser("voices", help="官方音色清单")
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
