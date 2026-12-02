#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
云知声 Unisound MaaS 音频能力统一客户端（纯标准库，零依赖）

覆盖 5 个能力：
  tts     同步语音合成（WebSocket，u2-tts，流式音频）
  asr     一句话语音识别（WebSocket，u2-asr，支持方言/热词）
  clone   声音克隆（HTTP：上传样本 + 克隆两步）
  design  音色设计（HTTP：文字描述生成音色）
  voices  系统音色表（内置）

鉴权优先级（显式预置优先，避免环境变量污染）：
  1) --api-key 参数
  2) scripts/config.json 的 {"api_key": "..."}
  3) 环境变量 UNISOUND_API_KEY

注意：TTS/ASR 走 WebSocket，标准库手写客户端（无 websockets 依赖）。
TTS 返回的 pcm 前有 8 字节 UTF-16LE "unis" 标记头，本脚本自动剥离。
"""

import argparse
import base64
import json
import os
import socket
import ssl
import struct
import sys
import urllib.error
import urllib.request
import uuid
import wave

BASE = "https://maas-api.unisound.com/v1"
WS_HOST = "maas-api.unisound.com"


# ---------------- 系统音色表（来自官方文档） ----------------
SYSTEM_VOICES = [
    {"id": "cn_male_chenyu", "name": "晨宇", "lang": "中文/菲律宾语", "dialect": "粤语、四川话、默认",
     "note": "唯一支持发音情绪(happy/angry/depressed/whisper/loudly/neutral)的音色"},
    {"id": "cn_male_chenyu_robot", "name": "晨宇机器人特效", "lang": "中文", "dialect": "-", "note": ""},
    {"id": "cn_male_chenyu_elderly", "name": "晨宇苍老", "lang": "中文", "dialect": "-", "note": ""},
    {"id": "cn_male_chenyu_steady", "name": "晨宇沉稳", "lang": "中文", "dialect": "-", "note": ""},
    {"id": "cn_male_chenyu_fluent", "name": "晨宇流利", "lang": "中文", "dialect": "-", "note": ""},
    {"id": "cn_female_shasha", "name": "莎莎", "lang": "中文/日/韩/泰/越/印尼/柬埔寨", "dialect": "-", "note": ""},
    {"id": "cn_female_jiajia", "name": "佳佳", "lang": "中文/印尼/马来/缅甸/老挝", "dialect": "-", "note": ""},
    {"id": "cn_female_ruolin", "name": "若琳", "lang": "中文", "dialect": "-", "note": ""},
    {"id": "cn_female_xiaodi_warm", "name": "晓迪温暖", "lang": "中文", "dialect": "-", "note": ""},
    {"id": "en_male_johnny", "name": "Johnny", "lang": "英语", "dialect": "-", "note": ""},
    {"id": "en_female_jane", "name": "Jane", "lang": "英语", "dialect": "-", "note": ""},
]

# 情绪取值
EMOTIONS = ["happy", "angry", "depressed", "whisper", "loudly", "neutral"]
# 方言取值
DIALECTS = ["default", "yueyu", "sichuan"]
# 采样率
SAMPLE_RATES = [8000, 16000, 24000, 32000]


def fail(msg):
    print("[错误] " + str(msg), file=sys.stderr)
    sys.exit(1)


def get_api_key(cli_key=None):
    """鉴权优先级：--api-key > config.json > 环境变量。"""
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
    env = os.environ.get("UNISOUND_API_KEY", "").strip()
    if env:
        return env
    fail("未找到 API Key：用 --api-key / scripts/config.json / 环境变量 UNISOUND_API_KEY 提供")


# ---------------- 纯标准库 WebSocket 客户端 ----------------
class WS:
    """最小 WebSocket 客户端：握手 + 文本/二进制帧收发 + ping/pong。"""

    def __init__(self, path, api_key, timeout=180):
        sock = socket.create_connection((WS_HOST, 443), timeout=timeout)
        self.sock = ssl.create_default_context().wrap_socket(sock, server_hostname=WS_HOST)
        self.sock.settimeout(timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (
            "GET %s HTTP/1.1\r\nHost: %s\r\n"
            "Upgrade: websocket\r\nConnection: Upgrade\r\n"
            "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n"
            "Authorization: Bearer %s\r\n\r\n"
        ) % (path, WS_HOST, key, api_key)
        self.sock.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("WebSocket 握手被关闭")
            buf += chunk
        head, self.buf = buf.split(b"\r\n\r\n", 1)
        status = head.split(b"\r\n")[0].decode(errors="replace")
        if "101" not in status:
            raise RuntimeError("WebSocket 握手失败: " + status + " | " + head.decode(errors="replace")[:300])

    def _exact(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise EOFError("连接已关闭")
            self.buf += chunk
        data, self.buf = self.buf[:n], self.buf[n:]
        return data

    def _send(self, payload, opcode):
        mask = os.urandom(4)
        n = len(payload)
        h = bytes([0x80 | opcode])
        if n < 126:
            h += bytes([0x80 | n])
        elif n < 65536:
            h += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            h += bytes([0x80 | 127]) + struct.pack(">Q", n)
        h += mask
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(h + masked)

    def send_text(self, s):
        self._send(s.encode("utf-8"), 1)

    def send_binary(self, b):
        self._send(b, 2)

    def recv(self):
        b1, b2 = self._exact(2)
        opcode = b1 & 0x0F
        masked = b2 & 0x80
        n = b2 & 0x7F
        if n == 126:
            n = struct.unpack(">H", self._exact(2))[0]
        elif n == 127:
            n = struct.unpack(">Q", self._exact(8))[0]
        mask = self._exact(4) if masked else None
        payload = self._exact(n)
        if mask:
            payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        return opcode, payload

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


def http_post(api_key, path, body, timeout=180):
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


def http_upload(api_key, path, purpose):
    """multipart 上传文件，返回 file_id。"""
    boundary = "----unisound" + uuid.uuid4().hex
    with open(path, "rb") as f:
        filedata = f.read()
    body = b""
    body += ("--" + boundary + "\r\n").encode()
    body += ("Content-Disposition: form-data; name=\"purpose\"\r\n\r\n" + purpose + "\r\n").encode()
    body += ("--" + boundary + "\r\n").encode()
    body += ("Content-Disposition: form-data; name=\"file\"; filename=\"%s\"\r\n" %
             os.path.basename(path)).encode()
    body += b"Content-Type: application/octet-stream\r\n\r\n"
    body += filedata + b"\r\n"
    body += ("--" + boundary + "--\r\n").encode()
    req = urllib.request.Request(
        BASE + "/files/upload", data=body,
        headers={"Authorization": "Bearer " + api_key,
                 "Content-Type": "multipart/form-data; boundary=" + boundary},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            d = json.load(r)
        br = d.get("base_resp", {})
        if br.get("status_code", 0) != 0:
            fail("上传失败: " + br.get("status_msg", str(d)))
        return d["file"]["file_id"]
    except urllib.error.HTTPError as e:
        fail("上传 HTTP %d: %s" % (e.code, e.read().decode("utf-8", "replace")[:600]))


def strip_unis_header(raw):
    """剥离云知声 pcm 前的 8 字节 'unis' UTF-16LE 标记头。"""
    if raw[:8] == b"u\x00n\x00i\x00s\x00":
        return raw[8:]
    return raw


def read_pcm16_mono(path):
    """读取音频为 16k/16bit/mono 裸 pcm。支持 wav（wave 模块）和 pcm（直接读）。"""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".wav":
        with wave.open(path, "rb") as w:
            ch, sw, fr = w.getnchannels(), w.getsampwidth(), w.getframerate()
            frames = w.readframes(w.getnframes())
        if sw != 2:
            fail("ASR 需要 16bit wav，当前 %d bit" % (sw * 8))
        # 转 mono
        if ch == 2:
            data = struct.unpack("<%dh" % (len(frames) // 2), frames)
            mono = b"".join(struct.pack("<h", (data[i] + data[i + 1]) // 2)
                            for i in range(0, len(data), 2))
            frames = mono
        elif ch != 1:
            fail("ASR 仅支持单声道/双声道 wav，当前 %d 声道" % ch)
        # 重采样到 16k（简单线性插值）
        if fr != 16000:
            frames = resample(frames, fr, 16000)
        return frames
    elif ext == ".pcm":
        raw = open(path, "rb").read()
        return strip_unis_header(raw)
    else:
        fail("ASR 仅支持 .wav / .pcm 输入（纯标准库无法解码 mp3，请先用 ffmpeg 转 wav）")


def resample(pcm, src_rate, dst_rate=16000):
    """简单线性插值重采样（16bit mono）。"""
    n = len(pcm) // 2
    if n == 0:
        return pcm
    samples = struct.unpack("<%dh" % n, pcm)
    out_n = int(n * dst_rate / src_rate)
    out = []
    for i in range(out_n):
        pos = i * src_rate / dst_rate
        i0 = int(pos)
        frac = pos - i0
        a = samples[i0] if i0 < n else samples[-1]
        b = samples[i0 + 1] if i0 + 1 < n else a
        out.append(int(a + (b - a) * frac))
    return struct.pack("<%dh" % len(out), *out)


def write_output(raw, out_path, fmt):
    """写音频文件：pcm 输出自动封 wav（避免裸 pcm 放不了）。"""
    if fmt == "pcm":
        raw = strip_unis_header(raw)
        with wave.open(out_path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(24000)  # 默认采样率，实际由用户 --sr 决定时不精确但可播
            w.writeframes(raw)
    else:
        with open(out_path, "wb") as f:
            f.write(raw)


# ---------------- 命令实现 ----------------
def cmd_tts(args):
    key = get_api_key(args.api_key)
    trace = "tts-" + uuid.uuid4().hex[:12]
    path = "/v1/ws/tts?model=u2-tts&trace_id=" + trace
    start = {
        "type": "start", "sid": trace, "text": args.text,
        "voice_setting": {
            "voice_id": args.voice,
            "volume": args.volume,
            "pitch": args.pitch,
            "bright": args.bright,
            "language": args.language,
        },
        "audio_setting": {
            "audio_sample_rate": args.sr,
            "format": args.format,
            "channel": 1,
        },
    }
    if args.speed is not None:
        start["voice_setting"]["speed"] = args.speed
    if args.emotion:
        start["voice_setting"]["emotion"] = args.emotion
    if args.dialect != "default":
        start["voice_setting"]["dialect"] = args.dialect

    ws = WS(path, key)
    ws.send_text(json.dumps(start, ensure_ascii=False))
    chunks = []
    try:
        while True:
            op, data = ws.recv()
            if op == 2:
                chunks.append(data)
            elif op == 1:
                f = json.loads(data)
                br = f.get("base_resp", {})
                if br.get("status_code", 0) != 0:
                    fail("TTS 失败: " + br.get("status_msg", str(f)))
                if f.get("end"):
                    break
            elif op == 9:
                ws._send(data, 10)  # pong
    finally:
        ws.close()
    raw = b"".join(chunks)
    if not raw:
        fail("TTS 返回空音频")
    out = args.output or "unisound_tts." + args.format
    with open(out, "wb") as f:
        f.write(raw)
    print("[TTS] 音色=%s 格式=%s 采样率=%d -> %s (%d bytes)" %
          (args.voice, args.format, args.sr, out, len(raw)))
    if args.format == "pcm":
        print("[提示] pcm 含 'unis' 标记头，用 asr 命令可直接识别；如需 wav 请用 --format mp3")


def cmd_asr(args):
    key = get_api_key(args.api_key)
    pcm = read_pcm16_mono(args.audio)
    trace = "asr-" + uuid.uuid4().hex[:12]
    path = "/v2/ws/asr/oneshot?model=u2-asr&trace_id=" + trace
    start = {
        "type": "start", "request_id": trace,
        "format": "pcm", "sample": "16k",
        "variable": "true" if args.interim else "false",
        "punctuation": "true", "post_proc": "true",
        "server_vad": "false",
    }
    if args.lang:
        start["language"] = args.lang
    if args.hotwords:
        start["hotwords"] = args.hotwords

    ws = WS(path, key)
    ws.send_text(json.dumps(start, ensure_ascii=False))
    try:
        # 分块发送（约 100ms @16k）
        for i in range(0, len(pcm), 3200):
            ws.send_binary(pcm[i:i + 3200])
        ws.send_text(json.dumps({"type": "end"}))
        final, interim = "", ""
        while True:
            op, data = ws.recv()
            if op == 1:
                f = json.loads(data)
                br = f.get("base_resp", {})
                if br.get("status_code", 0) != 0:
                    fail("ASR 失败: " + br.get("status_msg", str(f)))
                text = f.get("text", "")
                if f.get("type") == "variable":
                    interim = text
                elif f.get("type") == "fixed" and text:
                    final = text
                if f.get("end"):
                    # end 帧若带 text 且 final 为空，兜底
                    if text and not final:
                        final = text
                    break
            elif op == 9:
                ws._send(data, 10)
    finally:
        ws.close()
    print(final or interim or "(未识别到内容)")


def cmd_clone(args):
    key = get_api_key(args.api_key)
    print("[1/2] 上传样本音频...")
    fid = http_upload(key, args.sample, "voice_clone")
    print("    file_id=%s" % fid)
    print("[2/2] 执行声音克隆...")
    body = {
        "file_id": fid,
        "voice_id": args.voice_id,
        "model": "u2-tts-clone",
    }
    if args.preview_text:
        body["text"] = args.preview_text
    d = http_post(key, "/audio/voices/clone", body, timeout=240)
    br = d.get("base_resp", {})
    if br.get("status_code", 0) != 0:
        fail("克隆失败: " + br.get("status_msg", str(d)))
    print("[完成] voice_id=%s" % args.voice_id)
    if d.get("demo_audio"):
        print("        试听: %s" % d["demo_audio"])
    print("[提示] 用此音色合成: tts --voice %s --text \"...\"" % args.voice_id)


def cmd_design(args):
    key = get_api_key(args.api_key)
    body = {"prompt": args.prompt, "preview_text": args.preview_text}
    if args.voice_id:
        body["voice_id"] = args.voice_id
    d = http_post(key, "/audio/voices/design", body, timeout=240)
    br = d.get("base_resp", {})
    if br.get("status_code", 0) != 0:
        fail("音色设计失败: " + br.get("status_msg", str(d)))
    print("[完成] voice_id=%s" % d.get("voice_id"))
    if d.get("trial_audio"):
        print("        试听: %s" % d["trial_audio"])
    print("[提示] 用此音色合成: tts --voice %s --text \"...\"" % d.get("voice_id"))


def cmd_voices(args):
    if args.search:
        kw = args.search.lower()
        hits = [v for v in SYSTEM_VOICES if kw in v["id"].lower() or kw in v["name"].lower()]
        items = hits
    else:
        items = SYSTEM_VOICES
    print("云知声系统音色（共 %d 个%s）：" % (len(items), "，搜索: " + args.search if args.search else ""))
    for v in items:
        extra = (" | " + v["note"]) if v.get("note") else ""
        print("  %-28s %-12s %s%s" % (v["id"], v["name"], v["lang"], extra))
    print("\n方言：%s" % ", ".join(DIALECTS))
    print("情绪（仅 cn_male_chenyu/中文/default）：%s" % ", ".join(EMOTIONS))


def cmd_asr_long(args):
    """异步长音频转写：上传 -> 创建任务 -> 轮询结果。"""
    key = get_api_key(args.api_key)
    print("[1/3] 上传长音频...")
    fid = http_upload(key, args.audio, "a2t_async_input")
    print("    file_id=%s" % fid)
    ext = os.path.splitext(args.audio)[1].lower().lstrip(".")
    if ext not in ("mp3", "opus", "wav", "amr", "m4a", "ogg"):
        fail("异步转写支持 mp3/opus/wav/amr/m4a/ogg，当前: " + ext)
    body = {
        "file_id": fid,
        "model": "u2-asr",
        "format": ext,
        "language": args.lang,
        "enable_itn": True,
        "channel": 1,
    }
    print("[2/3] 创建转写任务...")
    d = http_post(key, "/audio/asr/tasks", body, timeout=120)
    br = d.get("base_resp", {})
    if br.get("status_code", 0) != 0:
        fail("创建任务失败: " + br.get("status_msg", str(d)))
    tid = d.get("task_id")
    if not tid:
        fail("响应中无 task_id: " + str(d))
    print("    task_id=%s" % tid)
    print("[3/3] 轮询结果（最长等待 %d 秒）..." % args.wait)
    import time
    deadline = time.time() + args.wait
    while time.time() < deadline:
        req = urllib.request.Request(
            BASE + "/audio/asr/tasks/" + tid,
            headers={"Authorization": "Bearer " + key}, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                res = json.load(r)
        except urllib.error.HTTPError as e:
            fail("查询失败 HTTP %d: %s" % (e.code, e.read().decode("utf-8", "replace")[:400]))
        status = res.get("status", "")
        if status == "Success":
            out = args.output or (os.path.splitext(args.audio)[0] + ".txt")
            results = res.get("results", [])
            lines = []
            for seg in results:
                spk = seg.get("speaker", "")
                txt = seg.get("text", "")
                lines.append(("[%s] " % spk if spk else "") + txt)
            with open(out, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) if lines else json.dumps(res, ensure_ascii=False, indent=2))
            print("[完成] %d 段 -> %s" % (len(results), out))
            for ln in lines[:5]:
                print("   " + ln)
            return
        if status == "Failed":
            fail("转写失败: " + json.dumps(res, ensure_ascii=False)[:500])
        time.sleep(3)
    fail("等待超时，任务仍未完成（task_id=%s，稍后用 API 查询）" % tid)


def build_parser():
    p = argparse.ArgumentParser(
        description="云知声 Unisound MaaS 音频能力客户端（tts/asr/clone/design/voices/asr-long）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="鉴权：--api-key > scripts/config.json > 环境变量 UNISOUND_API_KEY",
    )
    p.add_argument("--api-key", help="API Key（优先于配置和环境变量）")
    sub = p.add_subparsers(dest="cmd", required=True)

    t = sub.add_parser("tts", help="同步语音合成（WebSocket）")
    t.add_argument("--text", required=True, help="待合成文本（<500 字符）")
    t.add_argument("--voice", default="cn_male_chenyu", help="音色 ID（默认 cn_male_chenyu）")
    t.add_argument("--format", default="mp3", choices=["mp3", "pcm"], help="输出格式（默认 mp3）")
    t.add_argument("--sr", type=int, default=32000, choices=SAMPLE_RATES, help="采样率（默认 32000）")
    t.add_argument("--volume", type=int, default=50, help="音量 0-100（默认 50）")
    t.add_argument("--pitch", type=int, default=50, help="音高 0-100（默认 50）")
    t.add_argument("--bright", type=int, default=50, help="亮度 0-100（默认 50）")
    t.add_argument("--speed", type=int, help="语速 0-100（部分音色不支持）")
    t.add_argument("--language", default="zh", help="语种（默认 zh）")
    t.add_argument("--emotion", choices=EMOTIONS, help="发音情绪（仅 cn_male_chenyu）")
    t.add_argument("--dialect", default="default", choices=DIALECTS, help="方言（默认 default）")
    t.add_argument("--output", help="输出文件路径（默认 unisound_tts.<format>）")
    t.set_defaults(func=cmd_tts)

    a = sub.add_parser("asr", help="一句话语音识别（WebSocket，支持 .wav/.pcm）")
    a.add_argument("--audio", required=True, help="音频文件（.wav/.pcm）")
    a.add_argument("--lang", help="语种提示（如 zh-CN）")
    a.add_argument("--hotwords", nargs="*", help="热词列表")
    a.add_argument("--interim", action="store_true", help="输出中间结果")
    a.set_defaults(func=cmd_asr)

    c = sub.add_parser("clone", help="声音克隆（上传样本 wav + 克隆）")
    c.add_argument("--sample", required=True, help="参考音频（单声道 wav，5秒-2分钟）")
    c.add_argument("--voice-id", required=True, help="自定义音色 ID（字母开头，8-64 字符）")
    c.add_argument("--preview-text", help="试听文本（传了才返回试听音频 URL）")
    c.set_defaults(func=cmd_clone)

    d = sub.add_parser("design", help="音色设计（文字描述生成音色）")
    d.add_argument("--prompt", required=True, help="音色描述")
    d.add_argument("--preview-text", required=True, help="试听文本（15-100 汉字）")
    d.add_argument("--voice-id", help="自定义音色 ID（不传则自动生成）")
    d.set_defaults(func=cmd_design)

    v = sub.add_parser("voices", help="列出系统音色")
    v.add_argument("--search", help="搜索音色 ID 或名称")
    v.set_defaults(func=cmd_voices)

    al = sub.add_parser("asr-long", help="异步长音频转写（最长 5 小时）")
    al.add_argument("--audio", required=True, help="音频文件（mp3/wav/opus/amr/m4a/ogg）")
    al.add_argument("--lang", default="zh", help="语种（默认 zh）")
    al.add_argument("--output", help="结果 JSON 输出路径")
    al.add_argument("--wait", type=int, default=300, help="轮询最长等待秒数（默认 300）")
    al.set_defaults(func=cmd_asr_long)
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
