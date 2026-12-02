#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Rime 语音能力统一客户端（纯标准库，零依赖）

覆盖 5 个能力：
  tts       语音合成（HTTP POST，Coda 旗舰 / Mist v3 双模型，Accept 头选音频格式）
  asr       语音识别（WebSocket wss://stt.api.rime.ai/ws，16k 单声道 PCM16，支持自动语言检测/written/verbatim/tagged）
  voices    音色列表（公开 GET，无需 key，两种视图：清单 / 详情）
  oov       词汇覆盖检查（POST /oov，返回词典外单词）
  textnorm  文本规范化（POST /textnorm，预览数字/日期读法）

鉴权优先级（显式预置优先，避免环境变量污染）：
  1) --api-key 参数
  2) scripts/config.json 的 {"api_key": "..."}
  3) 环境变量 RIME_API_KEY

模型选择：TTS 由 host 决定（coda.api.rime.ai=Coda，mist.api.rime.ai=Mist v3），body 无需 modelId。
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

TTS_HOSTS = {
    "coda": "coda.api.rime.ai",     # 旗舰，313 音色，10 语种
    "mistv3": "mist.api.rime.ai",   # 低延迟，78 音色，英/法/德/西
}
STT_HOST = "stt.api.rime.ai"
STT_PATH = "/ws"
VOICES_HOST = "users.rime.ai"

# Accept 头 -> 扩展名
FORMATS = {
    "mp3": "audio/mpeg",
    "wav": "audio/wav",
    "opus": "audio/webm;codecs=opus",
    "ogg": "audio/ogg;codecs=opus",
    "pcm": "audio/L16",
    "pcmu": "audio/PCMU",
}
# BCP47 语言 tag
TTS_LANGS = ["en", "es", "fr", "pt", "de", "ja", "ar", "hi", "it", "nl"]
# STT 支持的 13 种语言
STT_LANGS = ["auto", "ar", "cmn", "de", "en", "es", "fr", "hi", "id", "it", "ja", "ko", "nl", "pt"]
STT_MODES = ["written", "verbatim", "tagged"]


def fail(msg):
    print("[错误] " + str(msg), file=sys.stderr)
    sys.exit(1)


def get_api_key(cli_key=None, need=True):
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
    env = os.environ.get("RIME_API_KEY", "").strip()
    if env:
        return env
    if need:
        fail("未找到 API Key：用 --api-key / scripts/config.json / 环境变量 RIME_API_KEY 提供")
    return ""


def http_request(api_key, url, body=None, headers=None, method="POST", timeout=120, raw=False):
    hs = {"Authorization": "Bearer " + api_key, "Content-Type": "application/json"}
    if headers:
        hs.update(headers)
    data = None
    if body is not None:
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=hs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            content = r.read()
            return content if raw else json.loads(content.decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:800]
        if e.code == 401:
            fail("鉴权失败（401）：key 无效/缺失，或账户无有效订阅及余额 —— " + detail)
        if e.code == 402:
            fail("余额不足（402）：请在 Rime dashboard 充值 —— " + detail)
        fail("HTTP %d: %s" % (e.code, detail))
    except urllib.error.URLError as e:
        fail("网络错误: %s" % e.reason)


# ---------------- 纯标准库 WebSocket 客户端（复用云知声实测实现） ----------------
class WS:
    def __init__(self, host, path, api_key, timeout=150, subprotocol=None):
        sock = socket.create_connection((host, 443), timeout=timeout)
        self.sock = ssl.create_default_context().wrap_socket(sock, server_hostname=host)
        self.sock.settimeout(timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        proto_hdr = ("Sec-WebSocket-Protocol: %s\r\n" % subprotocol) if subprotocol else ""
        req = (
            "GET %s HTTP/1.1\r\nHost: %s\r\n"
            "Upgrade: websocket\r\nConnection: Upgrade\r\n"
            "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n"
            "%sAuthorization: Bearer %s\r\n\r\n"
        ) % (path, host, key, proto_hdr, api_key)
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
            if "401" in status:
                fail("STT 鉴权失败（401）：key 无效或无权限")
            if "402" in status:
                fail("STT 余额不足（402）：请在 Rime dashboard 充值")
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


# ---------------- 命令实现 ----------------
def cmd_tts(args):
    key = get_api_key(args.api_key)
    host = TTS_HOSTS[args.model]
    accept = FORMATS[args.format]
    body = {
        "text": args.text,
        "speaker": args.voice,
        "lang": args.lang,
        "samplingRate": args.sr,
    }
    if args.speed != 1.0:
        # timeScaleFactor >1 变慢，<1 变快；--speed 是口语直觉（>1 变快），故取倒数
        body["timeScaleFactor"] = round(1.0 / args.speed, 4)
    url = "https://%s/" % host
    audio = http_request(key, url, body, headers={"Accept": accept}, timeout=180, raw=True)
    if not audio:
        fail("响应为空，请检查文本/音色/模型")
    # 非音频格式（错误 JSON）检测
    if audio[:1] in (b"{", b"[") and len(audio) < 2000:
        fail("API 返回错误: " + audio.decode("utf-8", "replace")[:400])
    out = args.output or ("rime_tts." + args.format)
    with open(out, "wb") as f:
        f.write(audio)
    print("[TTS] 模型=%s 音色=%s 语种=%s 格式=%s -> %s (%d bytes)" %
          (args.model, args.voice, args.lang, args.format, out, len(audio)))


def cmd_voices(args):
    get_api_key(args.api_key, need=False)  # 公开端点，不强制 key
    if args.detail:
        data = http_request("", "https://%s/data/voices/voice_details.json" % VOICES_HOST,
                            method="GET", timeout=60)
        items = data if isinstance(data, list) else []
        if args.model:
            items = [v for v in items if v.get("modelId") == args.model]
        if args.lang:
            items = [v for v in items if args.lang in (v.get("lang", ""), v.get("language", ""))]
        if args.search:
            kw = args.search.lower()
            items = [v for v in items if kw in str(v.get("speaker", "")).lower()
                     or kw in str(v.get("description", "")).lower()]
        for v in items[:args.limit]:
            styles = ",".join(v.get("styles", []) or [])
            print("%-18s %-8s %-6s %-14s %-10s %s | %s" % (
                v.get("speaker", ""), v.get("modelId", ""), v.get("lang", ""),
                v.get("gender", ""), v.get("age", ""),
                ("styles:" + styles) if styles else "", v.get("description", "")))
        print("\n共 %d 个音色（显示前 %d）" % (len(items), min(len(items), args.limit)))
    else:
        data = http_request("", "https://%s/data/voices/all-v2.json" % VOICES_HOST,
                            method="GET", timeout=60)
        total = 0
        for model in ("coda", "mistv3", "mistv2", "mist"):
            if model not in data:
                continue
            if args.model and model != args.model:
                continue
            print("\n=== %s ===" % model)
            for lang, voices in data[model].items():
                if args.lang and lang not in (args.lang, {"en": "eng", "es": "spa", "fr": "fra", "de": "ger",
                                                          "pt": "por", "ja": "jpn", "ar": "ara", "hi": "hin",
                                                          "it": "ita", "nl": "nld"}.get(args.lang, "")):
                    continue
                if args.search:
                    voices = [v for v in voices if args.search.lower() in v.lower()]
                if not voices:
                    continue
                print("  [%s] %d 个: %s" % (lang, len(voices), ", ".join(voices[:args.limit])))
                total += len(voices)
        print("\n总计 %d 个音色" % total)


def cmd_oov(args):
    key = get_api_key(args.api_key)
    d = http_request(key, "https://%s/oov" % VOICES_HOST, {"text": args.text}, timeout=60)
    if isinstance(d, list):
        print("[OOV] 词典外单词（%d 个）: %s" % (len(d), ", ".join(d) if d else "无，全部可发音"))
    else:
        print(json.dumps(d, ensure_ascii=False, indent=2))


def cmd_textnorm(args):
    key = get_api_key(args.api_key)
    d = http_request(key, "https://optimize.rime.ai/textnorm", {"text": args.text}, timeout=60)
    if isinstance(d, dict) and "normalized" in d:
        print("[文本规范化] " + d["normalized"])
    else:
        print(json.dumps(d, ensure_ascii=False, indent=2))


def cmd_asr(args):
    """STT：WebSocket 流式，16k 单声道 PCM16。"""
    key = get_api_key(args.api_key)
    audio_path = args.audio
    pcm_path = audio_path

    # 用 ffmpeg 转成 16k mono s16le（若非 .pcm）
    if not audio_path.lower().endswith(".pcm"):
        pcm_path = os.path.join(os.path.dirname(os.path.abspath(audio_path)),
                                "_rime_stt_" + os.path.basename(audio_path) + ".pcm")
        import subprocess
        cmd = ["ffmpeg", "-y", "-i", audio_path, "-ac", "1", "-ar", "16000",
               "-c:a", "pcm_s16le", "-f", "s16le", pcm_path]
        try:
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        except FileNotFoundError:
            fail("未找到 ffmpeg，请先安装（STT 需将音频转为 16k 单声道 PCM16）；或直接传 .pcm 文件")
        except subprocess.CalledProcessError:
            fail("ffmpeg 转换失败，请检查音频文件是否有效")

    with open(pcm_path, "rb") as f:
        pcm = f.read()
    if len(pcm) < 320:
        fail("音频太短（<100ms）")
    if len(pcm) % 2 != 0:
        pcm = pcm[:-1]
    if len(pcm) > 16 * 1024 * 1024:
        fail("音频超过 16MiB 限制，请切分后分段识别")

    # start 消息
    lang = args.language
    start = {"outputContract": "STREAMING_OUTPUT_CONTRACT_REVISED_HYPOTHESES"}
    if lang and lang != "auto":
        start["language"] = lang
    if args.mode != "written":
        start["mode"] = "TRANSCRIPTION_MODE_" + args.mode.upper()
    if args.hotwords:
        start["contextTerms"] = [w.strip() for w in args.hotwords.split(",") if w.strip()]

    ws = WS(STT_HOST, STT_PATH, key, timeout=150, subprotocol="rime.v1.json")
    try:
        ws.send_text(json.dumps({"start": start}))
        # 分块发送音频：每块 3200 字节（100ms），base64 编码
        chunk = 3200
        for i in range(0, len(pcm), chunk):
            b64 = base64.b64encode(pcm[i:i + chunk]).decode("ascii")
            ws.send_text(json.dumps({"audio": b64}))
        ws.send_text(json.dumps({"end": {}}))

        final_text = ""
        req_id = ""
        while True:
            opcode, payload = ws.recv()
            if opcode == 1:  # text frame
                try:
                    event = json.loads(payload.decode("utf-8"))
                except Exception:
                    continue
                if "started" in event:
                    req_id = event["started"].get("requestId", "")
                elif "hypothesis" in event:
                    final_text = event["hypothesis"].get("text", "") or ""
                    if args.stream:
                        print("\r\x1b[K" + final_text, end="", flush=True)
                elif "delta" in event:
                    final_text += event["delta"].get("text", "") or ""
                    if args.stream:
                        print("\r\x1b[K" + final_text, end="", flush=True)
                elif "done" in event:
                    done = event["done"]
                    text = done.get("text")
                    if text is not None:
                        final_text = text
                    lang_info = done.get("language", {})
                    print("[ASR] 语言=%s 时长音频=%d bytes request=%s" %
                          (lang_info.get("tag", "?"), len(pcm), req_id or done.get("requestId", "?")))
                    print(final_text)
                    if args.output:
                        with open(args.output, "w", encoding="utf-8") as f:
                            f.write(final_text)
                        print("  结果 -> %s" % args.output)
                    break
                elif "error" in event:
                    err = event["error"]
                    fail("STT 错误 %s: %s (request=%s)" %
                         (err.get("kind"), err.get("message"), err.get("requestId", "")))
                elif "cancelled" in event:
                    fail("STT 被取消")
            elif opcode == 9:  # ping -> pong
                ws._send(payload, 10)
    finally:
        if pcm_path != audio_path and os.path.exists(pcm_path):
            try:
                os.remove(pcm_path)
            except Exception:
                pass
        ws.close()


def build_parser():
    p = argparse.ArgumentParser(
        description="Rime 语音能力客户端（tts/asr/voices/oov/textnorm）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="鉴权：--api-key > scripts/config.json > 环境变量 RIME_API_KEY\n"
               "TTS 模型由 host 决定：coda=旗舰多语种，mistv3=低延迟；voices/oov 端点免费。",
    )
    p.add_argument("--api-key", help="API Key（优先于配置和环境变量）")
    sub = p.add_subparsers(dest="cmd", required=True)

    t = sub.add_parser("tts", help="语音合成（HTTP，Coda/Mist 双模型）")
    t.add_argument("--text", required=True, help="待合成文本（≤1000 字符）")
    t.add_argument("--voice", default="astra", help="音色 ID（默认 astra，用 voices 查全部）")
    t.add_argument("--model", default="coda", choices=list(TTS_HOSTS.keys()),
                   help="模型（默认 coda；mistv3 延迟更低）")
    t.add_argument("--lang", default="en", choices=TTS_LANGS, help="语种 BCP47 tag（默认 en）")
    t.add_argument("--format", default="mp3", choices=list(FORMATS.keys()), help="音频格式（默认 mp3）")
    t.add_argument("--sr", type=int, default=24000, help="采样率 Hz（默认 24000）")
    t.add_argument("--speed", type=float, default=1.0, help="语速倍率，>1 更快（默认 1）")
    t.add_argument("--output", help="输出文件路径")
    t.set_defaults(func=cmd_tts)

    a = sub.add_parser("asr", help="语音识别（WebSocket，16k 单声道 PCM，支持中文）")
    a.add_argument("--audio", required=True, help="音频文件（任意格式，自动用 ffmpeg 转 16k mono PCM；或传 .pcm）")
    a.add_argument("--language", default="auto", choices=STT_LANGS,
                   help="语种（默认 auto 自动检测；中文传 cmn）")
    a.add_argument("--mode", default="written", choices=STT_MODES,
                   help="转录模式 written/verbatim/tagged（默认 written）")
    a.add_argument("--hotwords", help="识别热词，逗号分隔（如 'Northwind Air,FlexPlus'）")
    a.add_argument("--stream", action="store_true", help="实时打印中间转录")
    a.add_argument("--output", help="结果输出路径")
    a.set_defaults(func=cmd_asr)

    v = sub.add_parser("voices", help="音色列表（公开免费）")
    v.add_argument("--detail", action="store_true", help="显示完整元数据（性别/年龄/风格/描述）")
    v.add_argument("--model", choices=["coda", "mistv3", "mistv2", "mist"], help="按模型筛选")
    v.add_argument("--lang", help="按语种筛选（如 en/eng/spa）")
    v.add_argument("--search", help="搜索音色名或描述")
    v.add_argument("--limit", type=int, default=20, help="每组显示数量（默认 20）")
    v.set_defaults(func=cmd_voices)

    o = sub.add_parser("oov", help="词汇覆盖检查（返回词典外单词）")
    o.add_argument("--text", required=True, help="待检查文本")
    o.set_defaults(func=cmd_oov)

    n = sub.add_parser("textnorm", help="文本规范化（预览数字/日期读法）")
    n.add_argument("--text", required=True, help="待规范化文本")
    n.set_defaults(func=cmd_textnorm)

    return p


def main():
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except KeyboardInterrupt:
        fail("已中断")
    except SystemExit:
        raise
    except Exception as e:
        fail("%s: %s" % (type(e).__name__, e))


if __name__ == "__main__":
    main()
