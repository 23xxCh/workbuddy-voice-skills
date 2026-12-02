#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
科大讯飞语音能力统一客户端（纯标准库，零依赖）

覆盖 2 个能力：
  tts   在线语音合成（流式版，wss://tts-api.xfyun.cn/v2/tts）
        发音人多风格、多语种、mp3/pcm/opus，语速/音量/音高可调
  asr   语音听写（流式版，wss://iat-api.xfyun.cn/v2/iat）
        中文普通话/英文/方言，动态修正，标点，最长 60s

鉴权：HMAC-SHA256 签名（APPID + APIKey + APISecret），签名参数拼在 WebSocket URL 上。
配置优先级：--config > scripts/config.json > 环境变量 XUNFEI_APP_ID / XUNFEI_API_KEY / XUNFEI_API_SECRET
"""

import argparse
import base64
import hashlib
import hmac
import json
import os
import socket
import ssl
import struct
import subprocess
import sys
import time
from email.utils import formatdate
from urllib.parse import quote, urlparse

TTS_HOST = "tts-api.xfyun.cn"
TTS_PATH = "/v2/tts"
ASR_HOST = "iat-api.xfyun.cn"
ASR_PATH = "/v2/iat"

# 常用发音人（完整列表去控制台开通，x4_ 前缀为新一代）
VOICES = ["xiaoyan", "x4_xiaoyan", "xiaoyuan", "x4_lingxiaoxuan", "x4_lingfeizhe",
          "x4_lingfeichen", "x4_lingxiaoqi", "x4_yilin", "x4_EnUs_Gavin_assist",
          "x4_EnUk_Ashleigh_assist", "x2_JaJp_ZhongCun", "x2_KoKr_Miya",
          "x2_SpEs_Aurora", "x2_FrRgM_Lisa", "x2_DeDe_Christiane", "x3_xiaoyue"]
# 音频编码
AUE_FORMATS = {"raw": "raw", "mp3": "lame", "opus": "opus", "opus-wb": "opus-wb"}
# ASR 语种
ASR_LANGS = ["zh_cn", "en_us"]


def fail(msg):
    print("[错误] " + str(msg), file=sys.stderr)
    sys.exit(1)


def load_config(cli_cfg=None):
    cfg = {}
    if cli_cfg and os.path.exists(cli_cfg):
        try:
            cfg = json.load(open(cli_cfg, encoding="utf-8"))
        except Exception as e:
            fail("读取配置文件失败: %s" % e)
    if not cfg.get("app_id"):
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
        if os.path.exists(p):
            try:
                d = json.load(open(p, encoding="utf-8"))
                for k in ("app_id", "api_key", "api_secret"):
                    if d.get(k):
                        cfg[k] = d[k]
            except Exception:
                pass
    for k, env in [("app_id", "XUNFEI_APP_ID"), ("api_key", "XUNFEI_API_KEY"),
                   ("api_secret", "XUNFEI_API_SECRET")]:
        if not cfg.get(k) and os.environ.get(env):
            cfg[k] = os.environ[env]
    missing = [k for k in ("app_id", "api_key", "api_secret") if not cfg.get(k)]
    if missing:
        fail("缺少配置 %s：用 --config / scripts/config.json / 环境变量 XUNFEI_APP_ID 等提供" % ",".join(missing))
    if str(cfg["app_id"]).startswith("YOUR_"):
        fail("config.json 仍是模板，请填入真实的 APPID/APIKey/APISecret")
    return cfg


def build_auth_url(host, path, api_key, api_secret):
    """HMAC-SHA256 签名，生成带鉴权参数的 wss URL。"""
    date = formatdate(timeval=None, localtime=False, usegmt=True)
    sig_origin = "host: %s\ndate: %s\nGET %s HTTP/1.1" % (host, date, path)
    signature = base64.b64encode(
        hmac.new(api_secret.encode("utf-8"), sig_origin.encode("utf-8"), hashlib.sha256).digest()
    ).decode("ascii")
    auth_origin = ('api_key="%s", algorithm="hmac-sha256", '
                   'headers="host date request-line", signature="%s"') % (api_key, signature)
    authorization = base64.b64encode(auth_origin.encode("utf-8")).decode("ascii")
    return ("wss://%s%s?authorization=%s&date=%s&host=%s" %
            (host, path, quote(authorization), quote(date), quote(host)))


# ---------------- 纯标准库 WebSocket 客户端（支持文本帧收发） ----------------
class WS:
    def __init__(self, auth_url, host, timeout=60):
        u = urlparse(auth_url)
        target = u.path + "?" + u.query
        sock = socket.create_connection((host, 443), timeout=timeout)
        self.sock = ssl.create_default_context().wrap_socket(sock, server_hostname=host)
        self.sock.settimeout(timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        req = ("GET %s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
               "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n") % (target, host, key)
        self.sock.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            c = self.sock.recv(4096)
            if not c:
                raise RuntimeError("WebSocket 握手被关闭")
            buf += c
        head, self.buf = buf.split(b"\r\n\r\n", 1)
        status = head.split(b"\r\n")[0].decode(errors="replace")
        if "101" not in status:
            body = head.decode(errors="replace")
            if "401" in status or "signature" in body:
                fail("讯飞鉴权失败（401）：检查 APPID/APIKey/APISecret 是否匹配、系统时间是否准确 —— " + body[:300])
            if "403" in status:
                fail("讯飞拒绝（403）：时钟偏移>5分钟或 IP 白名单 —— " + body[:300])
            raise RuntimeError("WebSocket 握手失败: " + status + " | " + body[:300])

    def _exact(self, n):
        while len(self.buf) < n:
            c = self.sock.recv(65536)
            if not c:
                raise EOFError("连接已关闭")
            self.buf += c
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

    def send_json(self, obj):
        self._send(json.dumps(obj, ensure_ascii=False).encode("utf-8"), 1)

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


# ---------------- TTS ----------------
def cmd_tts(args):
    cfg = load_config(args.config)
    url = build_auth_url(TTS_HOST, TTS_PATH, cfg["api_key"], cfg["api_secret"])
    aue = AUE_FORMATS[args.format]
    business = {
        "aue": aue,
        "vcn": args.voice,
        "speed": args.speed,
        "volume": args.volume,
        "pitch": args.pitch,
        "tte": "utf8",  # 关键：文本按 UTF-8 编码，否则中文合成出乱码
    }
    if args.format == "mp3":
        business["sfl"] = 1  # mp3 流式返回必须
    if args.sample_rate == 8000:
        business["auf"] = "audio/L16;rate=8000"
    else:
        business["auf"] = "audio/L16;rate=16000"
    text_b64 = base64.b64encode(args.text.encode("utf-8")).decode("ascii")
    first = {
        "common": {"app_id": cfg["app_id"]},
        "business": business,
        "data": {"status": 2, "text": text_b64},
    }
    ws = WS(url, TTS_HOST, timeout=120)
    audio = bytearray()
    sid = ""
    try:
        ws.send_json(first)
        while True:
            opcode, payload = ws.recv()
            if opcode != 1:
                continue
            try:
                d = json.loads(payload.decode("utf-8"))
            except Exception:
                continue
            code = d.get("code", -1)
            if code != 0:
                fail("讯飞 TTS 错误 %s: %s" % (code, d.get("message", "")))
            if d.get("sid"):
                sid = d["sid"]
            data = d.get("data")
            if not data:
                continue
            if data.get("audio"):
                audio.extend(base64.b64decode(data["audio"]))
            if data.get("status") == 2:
                break
    finally:
        ws.close()
    if not audio:
        fail("未收到音频数据（sid=%s），检查发音人是否已开通：%s" % (sid, args.voice))
    out = args.output or ("xf_tts." + args.format)
    with open(out, "wb") as f:
        f.write(audio)
    print("[TTS] 发音人=%s 格式=%s 语速=%s 音量=%s -> %s (%d bytes, sid=%s)" %
          (args.voice, args.format, args.speed, args.volume, out, len(audio), sid))


# ---------------- ASR ----------------
def to_pcm16k(path):
    """把任意音频转成 16k mono s16le PCM，返回临时文件路径。"""
    if path.lower().endswith(".pcm"):
        return path, False
    tmp = os.path.join(os.path.dirname(os.path.abspath(path)), "_xf_stt_" + os.path.basename(path) + ".pcm")
    cmd = ["ffmpeg", "-y", "-i", path, "-ac", "1", "-ar", "16000",
           "-c:a", "pcm_s16le", "-f", "s16le", tmp]
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    except FileNotFoundError:
        fail("未找到 ffmpeg，请先安装；或直接传 16k mono 的 .pcm 文件")
    except subprocess.CalledProcessError:
        fail("ffmpeg 转换失败，请检查音频文件是否有效")
    return tmp, True


def cmd_asr(args):
    cfg = load_config(args.config)
    pcm_path, is_tmp = to_pcm16k(args.audio)
    with open(pcm_path, "rb") as f:
        pcm = f.read()
    if is_tmp:
        try:
            os.remove(pcm_path)
        except Exception:
            pass
    if len(pcm) < 1280:
        fail("音频太短（<80ms）")
    # 会话最长 60s：16k*2 bytes/s = 32000 B/s
    if len(pcm) > 60 * 32000:
        fail("音频超过 60 秒限制，请切分后分段识别")
    if len(pcm) % 2 != 0:
        pcm = pcm[:-1]

    url = build_auth_url(ASR_HOST, ASR_PATH, cfg["api_key"], cfg["api_secret"])
    business = {
        "language": args.language,
        "domain": "iat",
        "accent": args.accent,
        "ptt": 1 if args.punctuation else 0,
    }
    if args.dynamic:
        business["dwa"] = "wpgs"
    frame = 1280  # 40ms @16k 16bit mono
    frames = [pcm[i:i + frame] for i in range(0, len(pcm), frame)]
    if not frames:
        fail("无有效音频帧")

    ws = WS(url, ASR_HOST, timeout=60)
    full_text = ""
    sid = ""
    try:
        # 首帧 status=0，带 common/business
        first = {
            "common": {"app_id": cfg["app_id"]},
            "business": business,
            "data": {"status": 0, "format": "audio/L16;rate=16000",
                     "encoding": "raw", "audio": base64.b64encode(frames[0]).decode("ascii")},
        }
        ws.send_json(first)
        # 中间帧 status=1
        for fr in frames[1:]:
            ws.send_json({"data": {"status": 1, "format": "audio/L16;rate=16000",
                                   "encoding": "raw", "audio": base64.b64encode(fr).decode("ascii")}})
            time.sleep(0.04)  # 40ms 间隔
        # 结束帧 status=2
        ws.send_json({"data": {"status": 2}})

        while True:
            opcode, payload = ws.recv()
            if opcode != 1:
                continue
            try:
                d = json.loads(payload.decode("utf-8"))
            except Exception:
                continue
            if d.get("sid"):
                sid = d["sid"]
            code = d.get("code", -1)
            if code != 0:
                fail("讯飞 ASR 错误 %s: %s" % (code, d.get("message", "")))
            data = d.get("data") or {}
            result = data.get("result") or {}
            ws_list = result.get("ws") or []
            # 动态修正 rpl 时需回退替换
            pgs = result.get("pgs", "")
            if pgs == "rpl" and args.dynamic:
                full_text = ""  # 简化处理：rpl 时以最新片段重建（多段替换场景有限）
            for w in ws_list:
                for cw in w.get("cw", []):
                    full_text += cw.get("w", "")
            if args.stream and full_text:
                print("\r\x1b[K" + full_text, end="", flush=True)
            if data.get("status") == 2:
                break
    finally:
        ws.close()
    print("[ASR] 语种=%s 时长约=%.1fs sid=%s" %
          (args.language, len(pcm) / 32000.0, sid))
    print(full_text)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(full_text)
        print("  结果 -> %s" % args.output)


def build_parser():
    p = argparse.ArgumentParser(
        description="科大讯飞语音客户端（tts/asr），HMAC-SHA256 鉴权 + 手写 WebSocket，纯标准库",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="配置：--config > scripts/config.json > 环境变量 XUNFEI_APP_ID/XUNFEI_API_KEY/XUNFEI_API_SECRET",
    )
    p.add_argument("--config", help="配置文件路径（含 app_id/api_key/api_secret）")
    sub = p.add_subparsers(dest="cmd", required=True)

    t = sub.add_parser("tts", help="在线语音合成（流式版）")
    t.add_argument("--text", required=True, help="待合成文本（<8000 字节）")
    t.add_argument("--voice", default="xiaoyan", help="发音人（默认 xiaoyan，需控制台开通）")
    t.add_argument("--format", default="mp3", choices=list(AUE_FORMATS.keys()), help="音频格式（默认 mp3）")
    t.add_argument("--sample-rate", type=int, default=16000, choices=[8000, 16000], help="采样率（默认 16000）")
    t.add_argument("--speed", type=int, default=50, help="语速 0-100（默认 50）")
    t.add_argument("--volume", type=int, default=50, help="音量 0-100（默认 50）")
    t.add_argument("--pitch", type=int, default=50, help="音高 0-100（默认 50）")
    t.add_argument("--output", help="输出文件路径")
    t.set_defaults(func=cmd_tts)

    a = sub.add_parser("asr", help="语音听写（流式版，中文/英文/方言）")
    a.add_argument("--audio", required=True, help="音频文件（自动用 ffmpeg 转 16k mono；或传 .pcm）")
    a.add_argument("--language", default="zh_cn", choices=ASR_LANGS, help="语种（默认 zh_cn，英文 en_us）")
    a.add_argument("--accent", default="mandarin", help="方言（默认 mandarin）")
    a.add_argument("--punctuation", action="store_true", default=True, help="添加标点（默认开启）")
    a.add_argument("--dynamic", action="store_true", help="开启动态修正（仅中文普通话，需控制台开通）")
    a.add_argument("--stream", action="store_true", help="实时打印中间识别结果")
    a.add_argument("--output", help="结果输出路径")
    a.set_defaults(func=cmd_asr)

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
