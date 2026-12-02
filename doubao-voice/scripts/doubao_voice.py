#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
豆包语音（火山引擎）统一命令行客户端 —— 零第三方依赖，仅用 Python 标准库。

支持能力（对应控制台左侧菜单）：
  tts           语音合成 3.0（HTTP 流式，已实测可用）
  voices        音色库列表（本地内置 3.0 音色清单，可搜索）
  asr           语音识别（录音文件转写：提交 / 查询 / 自动轮询）
  translate     机器翻译（文本互译）
  podcast       语音播客（SSE 流式）
  voice-clone   声音复刻（注册音色）
  voice-design  音色设计（文字/图片生成音色）
  voice-query   音色查询（训练状态、剩余次数、试听）
  interpreter   同声传译（WebSocket 连通性自检 + 协议说明）
  realtime      实时语音（WebSocket 连通性自检 + 协议说明）

鉴权：新版控制台 API Key（形如 UUID），优先级：
  1) 命令行 --api-key
  2) 环境变量 DOUBAO_VOICE_API_KEY
  3) 本脚本同级目录的 config.json  {"api_key": "..."}

用法示例：
  python doubao_voice.py tts --text "你好，世界" --output hello.mp3
  python doubao_voice.py voices --search 团子
  python doubao_voice.py asr --url https://example.com/a.mp3 --poll
  python doubao_voice.py translate --text "你好" --target en
  python doubao_voice.py podcast --topic "人工智能" --output podcast.mp3
"""

import argparse
import base64
import json
import os
import ssl
import struct
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------
VOICE_BASE = "https://voice.cn-beijing.volces.com/api/v3"
OPEN_BASE = "https://openspeech.bytedance.com/api/v3"

RESOURCE = {
    "tts3": "seed-tts-3.0",
    "tts3_new": "volc.service_type.10029",   # 部分账号新版 TTS3.0 用此资源号
    "icl2": "seed-icl-2.0",                  # 声音复刻 2.0
    "asr2": "volc.seedasr.auc",              # 录音文件识别 2.0
    "asr1": "volc.bigasr.auc",               # 录音文件识别 1.0
    "mt": "volc.speech.mt",                  # 机器翻译
    "podcast": "volc.service_type.10050",    # 语音播客
    "interpreter": "volc.service_type.10053",# 同声传译 2.0（官方当前固定值）
}

DEFAULT_VOICE = "multi_female_tuanzi_v3_uranus_bigtts"
DEFAULT_MODEL = "doubao-seed-tts-3.0"

# 内置 TTS 3.0 音色（节选高频，完整见 references/voices.md）
VOICES = [
    ("multi_female_xiaohe_taiwan_v3_uranus_bigtts", "小何 3.0", "通用", "中文"),
    ("multi_male_taocheng_v3_uranus_bigtts", "小天 3.0", "通用", "中文"),
    ("multi_male_m191_v3_uranus_bigtts", "云舟 3.0", "通用", "中文"),
    ("multi_female_tuanzi_v3_uranus_bigtts", "团子 3.0", "通用", "中文"),
    ("multi_female_dacey_v3_uranus_bigtts", "Dacey 3.0", "通用", "英语"),
    ("multi_male_jamie_v3_uranus_bigtts", "Jamie 3.0", "通用", "英语"),
    ("multi_male_tim_v3_uranus_bigtts", "Tim 3.0", "陪聊", "英语"),
    ("multi_female_stokie_v3_uranus_bigtts", "Stokie 3.0", "通用", "英语"),
    ("multi_male_benukaudiobook_v3_uranus_bigtts", "Tobias 3.0", "通用", "英语"),
    ("multi_male_audiobooknick_v3_uranus_bigtts", "Peter 3.0", "通用", "英语"),
    ("multi_female_lisaamused_v3_uranus_bigtts", "Grace 3.0", "通用", "英语"),
    ("multi_female_lisa_v3_uranus_bigtts", "Lisa 3.0", "通用", "英语"),
    ("multi_male_m208_v3_uranus_bigtts", "Levi 3.0", "通用", "英语"),
    ("multi_female_sarah_v3_uranus_bigtts", "Sarah 3.0", "通用", "英语"),
    ("multi_female_zendaya_p1_v3_uranus_bigtts", "Garrity 3.0", "通用", "英语"),
    ("multi_male_valentino_v3_uranus_bigtts", "Valentino 3.0", "通用", "英语"),
    ("multi_male_brad_pitt_p1_v3_uranus_bigtts", "Ollerton 3.0", "通用", "英语"),
    ("multi_male_tom_hiddleston_p1_v3_uranus_bigtts", "Tom 3.0", "通用", "英语"),
    ("multi_female_bv173_v3_uranus_bigtts", "Diana 3.0", "通用", "英语"),
    ("multi_female_audiobookkimberly_v3_uranus_bigtts", "Kimberly 3.0", "通用", "英语"),
    ("multi_female_zhishuaiyingzi_v3_uranus_bigtts", "直率英子 3.0", "通用", "中文"),
    ("multi_male_silang_v3_uranus_bigtts", "四郎 3.0", "通用", "中文"),
    ("multi_male_ruyaqingnian_v3_uranus_bigtts", "儒雅青年 3.0", "通用", "中文"),
    ("multi_male_xionger_v3_uranus_bigtts", "熊二 3.0", "通用", "中文"),
    ("multi_female_yingtaowanzi_v3_uranus_bigtts", "樱桃丸子 3.0", "通用", "中文"),
    ("multi_male_naiqimengwa_v3_uranus_bigtts", "奶气萌娃 3.0", "通用", "中文"),
    ("multi_female_popo_v3_uranus_bigtts", "婆婆 3.0", "通用", "中文"),
    ("multi_male_baqiqingshu_v3_uranus_bigtts", "霸气青叔 3.0", "通用", "中文"),
    ("multi_female_jitangmei_v3_uranus_bigtts", "鸡汤妹妹 3.0", "通用", "中文"),
    ("multi_male_cixingjieshuonan_v3_uranus_bigtts", "磁性解说男声 3.0", "通用", "中文"),
    ("multi_male_gaolengchenwen_v3_uranus_bigtts", "高冷沉稳 3.0", "通用", "中文"),
    ("multi_male_lubanqihao_v3_uranus_bigtts", "鲁班七号 3.0", "通用", "中文"),
    ("multi_female_jiaochuannv_v3_uranus_bigtts", "娇喘女声 3.0", "通用", "中文"),
    ("multi_female_linxiao_v3_uranus_bigtts", "林潇 3.0", "通用", "中文"),
    ("multi_female_lingling_v3_uranus_bigtts", "玲玲姐姐 3.0", "通用", "中文"),
    ("multi_female_chunribu_v3_uranus_bigtts", "春日部姐姐 3.0", "陪聊", "中文"),
    ("multi_male_tangseng_v3_uranus_bigtts", "唐僧 3.0", "通用", "中文"),
    ("multi_male_zhuangzhou_v3_uranus_bigtts", "庄周 3.0", "通用", "中文"),
    ("multi_male_kailangdidi_v3_uranus_bigtts", "开朗弟弟 3.0", "陪聊", "中文"),
    ("multi_male_zhubajie_v3_uranus_bigtts", "猪八戒 3.0", "通用", "中文"),
    ("multi_female_ganmaodianyin_v3_uranus_bigtts", "感冒电音姐姐 3.0", "通用", "中文"),
    ("multi_female_chanmeinv_v3_uranus_bigtts", "谄媚女声 3.0", "通用", "中文"),
    ("multi_female_nvleishen_v3_uranus_bigtts", "女雷神 3.0", "通用", "中文"),
    ("multi_female_qinqienv_v3_uranus_bigtts", "亲切女声 3.0", "通用", "中文"),
    ("multi_male_kuailexiaodong_v3_uranus_bigtts", "快乐小东 3.0", "通用", "中文"),
    ("multi_male_kailangxuezhang_v3_uranus_bigtts", "开朗学长 3.0", "通用", "中文"),
    ("multi_female_wenjingmaomao_v3_uranus_bigtts", "文静毛毛 3.0", "通用", "中文"),
    ("multi_male_qingshuangnanda_v3_uranus_bigtts", "清爽男大 3.0", "通用", "中文"),
    ("multi_female_wuzetian_v3_uranus_bigtts", "武则天 3.0", "通用", "中文"),
    ("multi_female_gujie_v3_uranus_bigtts", "顾姐 3.0", "通用", "中文"),
    ("multi_male_guanggaojieshuo_v3_uranus_bigtts", "广告解说 3.0", "通用", "中文"),
    ("multi_female_mizai_v3_uranus_bigtts", "黑猫侦探社咪仔 3.0", "通用", "中文"),
    ("multi_male_yizhipiannan_v3_uranus_bigtts", "译制片男 3.0", "视频配音", "中文"),
    ("multi_female_tvbnv_v3_uranus_bigtts", "TVB女声 3.0", "视频配音", "中文"),
    ("multi_female_peiqi_v3_uranus_bigtts", "佩奇猪 3.0", "视频配音", "中文"),
    ("multi_male_qingcang_v3_uranus_bigtts", "擎苍 3.0", "有声阅读", "中文"),
    ("multi_male_xuanyijieshuo_v3_uranus_bigtts", "悬疑解说 3.0", "有声阅读", "中文"),
    ("multi_female_wenroushunv_v3_uranus_bigtts", "温柔淑女 3.0", "通用", "中文"),
    ("multi_male_youyoujunzi_v3_uranus_bigtts", "悠悠君子 3.0", "通用", "中文"),
    ("multi_female_dina_v3_uranus_bigtts", "Dina 3.0", "通用", "英语"),
    ("multi_female_fatma_v3_uranus_bigtts", "Fatma 3.0", "通用", "英语"),
    ("multi_male_youssef_v3_uranus_bigtts", "Youssef 3.0", "通用", "英语"),
    ("multi_female_bv081_v3_uranus_bigtts", "Stella 3.0", "通用", "英语"),
    ("multi_male_sven_v3_uranus_bigtts", "Sven 3.0", "通用", "英语"),
    ("multi_male_adam-imitation_v3_uranus_bigtts", "Rowan 3.0", "通用", "英语"),
    ("multi_male_alberto_v3_uranus_bigtts", "Alberto 3.0", "通用", "英语"),
    ("multi_male_alex_v3_uranus_bigtts", "Alex 3.0", "通用", "英语"),
    ("multi_female_allison_v3_uranus_bigtts", "Allison 3.0", "通用", "英语"),
    ("multi_female_authoritative-british_v3_uranus_bigtts", "Charlotte 3.0", "通用", "英语"),
    ("multi_female_authoritative-informative_v3_uranus_bigtts", "Margaret 3.0", "通用", "英语"),
    ("multi_male_bill-jones_v3_uranus_bigtts", "Jones 3.0", "通用", "英语"),
    ("multi_male_bill_jones_corey_v3_uranus_bigtts", "Bill 3.0", "通用", "英语"),
    ("multi_female_brittney_v3_uranus_bigtts", "Brittney 3.0", "通用", "英语"),
    ("multi_female_brittney_pimintel_v3_uranus_bigtts", "Zoe 3.0", "通用", "英语"),
    ("multi_male_bruce_v3_uranus_bigtts", "Adrian 3.0", "通用", "英语"),
    ("multi_male_chandler_p1_v3_uranus_bigtts", "Leo 3.0", "通用", "英语"),
    ("multi_male_cowboy-bob_v3_uranus_bigtts", "Bob 3.0", "通用", "英语"),
    ("multi_male_cowboy_john_b_v3_uranus_bigtts", "John 3.0", "通用", "英语"),
    ("multi_male_david_v3_uranus_bigtts", "David 3.0", "通用", "英语"),
    ("multi_male_deep-voice_v3_uranus_bigtts", "Orion 3.0", "通用", "英语"),
    ("multi_male_diyuwenrounan_v3_uranus_bigtts", "Julian 3.0", "通用", "英语"),
    ("multi_male_evil-guy-oxley_v3_uranus_bigtts", "Harrison 3.0", "通用", "英语"),
    ("multi_male_excited-male-voice_v3_uranus_bigtts", "Jasper 3.0", "通用", "英语"),
    ("multi_male_father-christmas_v3_uranus_bigtts", "Alfred 3.0", "通用", "英语"),
    ("multi_female_female_tutor_ms-jenny_v3_uranus_bigtts", "Holly 3.0", "通用", "英语"),
    ("multi_male_fernando-martinez_v3_uranus_bigtts", "Felix 3.0", "通用", "英语"),
    ("multi_male_godfather_v3_uranus_bigtts", "Godfather 3.0", "通用", "英语"),
    ("multi_male_gollum_v3_uranus_bigtts", "Gollum 3.0", "通用", "英语"),
    ("multi_male_hades_v3_uranus_bigtts", "Beau 3.0", "通用", "英语"),
    ("multi_female_hayley_v3_uranus_bigtts", "Hayley 3.0", "通用", "英语"),
    ("multi_female_jane_v3_uranus_bigtts", "Jane 3.0", "通用", "英语"),
    ("multi_female_jenny_v3_uranus_bigtts", "Jenny 3.0", "通用", "英语"),
    ("multi_male_jidongchuanjiaoshi_v3_uranus_bigtts", "Blaze 3.0", "通用", "英语"),
    ("multi_male_jimmy_v3_uranus_bigtts", "Jimmy 3.0", "通用", "英语"),
    ("multi_female_joanne_v3_uranus_bigtts", "Joanne 3.0", "通用", "英语"),
    ("multi_male_joker_v3_uranus_bigtts", "Joker 3.0", "通用", "英语"),
    ("multi_male_josh_v3_uranus_bigtts", "Josh 3.0", "通用", "英语"),
    ("multi_male_josh_coery_v3_uranus_bigtts", "Josiah 3.0", "通用", "英语"),
    ("multi_male_kevin_v3_uranus_bigtts", "Kevin 3.0", "通用", "英语"),
    ("multi_male_knightley_v3_uranus_bigtts", "Knightley 3.0", "通用", "英语"),
    ("multi_female_lana_del_rey_kelley_d_p1_v3_uranus_bigtts", "Lynn 3.0", "通用", "英语"),
    ("multi_female_lana_del_rey_parky_s_p1_v3_uranus_bigtts", "Ivy 3.0", "通用", "英语"),
    ("multi_female_mel_v3_uranus_bigtts", "Mel 3.0", "通用", "英语"),
    ("multi_male_michael_v3_uranus_bigtts", "Hank 3.0", "通用", "英语"),
    ("multi_male_michael-mouse_v3_uranus_bigtts", "Chip 3.0", "通用", "英语"),
    ("multi_male_michael_kevin_v3_uranus_bigtts", "Michael_Kevin 3.0", "通用", "英语"),
    ("multi_female_natasha_v3_uranus_bigtts", "Natasha 3.0", "通用", "英语"),
    ("multi_female_pleasant-female_v3_uranus_bigtts", "Elaine 3.0", "通用", "英语"),
    ("multi_female_rachel_p1_v3_uranus_bigtts", "Rachel 3.0", "通用", "英语"),
    ("multi_male_ronald_v3_uranus_bigtts", "Ronald 3.0", "通用", "英语"),
    ("multi_male_russell_v3_uranus_bigtts", "Russell 3.0", "通用", "英语"),
    ("multi_female_scarlet_p1_v3_uranus_bigtts", "Scarlet 3.0", "通用", "英语"),
    ("multi_male_valentino_corey_v3_uranus_bigtts", "Clark 3.0", "通用", "英语"),
    ("multi_male_marcus_v3_uranus_bigtts", "Marcus 3.0", "通用", "英语"),
    ("multi_male_motivational-coach_v3_uranus_bigtts", "Rory 3.0", "通用", "英语"),
    ("multi_female_myra_v3_uranus_bigtts", "Myra 3.0", "通用", "英语"),
    ("multi_female_myra_cmb_v3_uranus_bigtts", "Sunny 3.0", "通用", "英语"),
    ("multi_female_nadia_v3_uranus_bigtts", "Blair 3.0", "通用", "英语"),
    ("multi_male_ryan_v3_uranus_bigtts", "Ryan 3.0", "通用", "英语"),
    ("multi_female_sharron_v3_uranus_bigtts", "Sharron 3.0", "通用", "英语"),
    ("multi_male_simba_p1_v3_uranus_bigtts", "Simba 3.0", "通用", "英语"),
    ("multi_female_skye_v3_uranus_bigtts", "Skye 3.0", "通用", "英语"),
    ("multi_female_wenrouzhishijieshuonv_v3_uranus_bigtts", "Megan 3.0", "通用", "英语"),
    ("multi_female_xinwenjieshuonv_v3_uranus_bigtts", "Kayla 3.0", "通用", "英语"),
    ("multi_male_yangguangjieshuonan_v3_uranus_bigtts", "Dylan 3.0", "通用", "英语"),
    ("multi_male_angel_v3_uranus_bigtts", "Angel 3.0", "通用", "英语"),
    ("multi_female_bv084_v3_uranus_bigtts", "Gracie 3.0", "通用", "英语"),
    ("multi_male_dani_v3_uranus_bigtts", "Dani 3.0", "通用", "英语"),
    ("multi_male_francisc_v3_uranus_bigtts", "Francisc 3.0", "通用", "英语"),
    ("multi_male_guillem_v3_uranus_bigtts", "Guillem 3.0", "通用", "英语"),
    ("multi_female_ht_mx_f6_v3_uranus_bigtts", "Marisol 3.0", "通用", "英语"),
    ("multi_male_mariano_v3_uranus_bigtts", "Mariano 3.0", "通用", "英语"),
    ("multi_female_romina_v3_uranus_bigtts", "Romina 3.0", "通用", "英语"),
    ("multi_female_fr_bv078_v3_uranus_bigtts", "Simone 3.0", "通用", "英语"),
    ("multi_female_fr_f47_v3_uranus_bigtts", "Camille 3.0", "通用", "英语"),
    ("multi_male_fr_m29_v3_uranus_bigtts", "Maurice 3.0", "通用", "英语"),
    ("multi_male_usseau_v3_uranus_bigtts", "Usseau 3.0", "通用", "英语"),
    ("multi_male_bv160_v3_uranus_bigtts", "Rocco 3.0", "通用", "英语"),
    ("multi_male_bv160dialogue_v3_uranus_bigtts", "Jude 3.0", "通用", "英语"),
    ("multi_male_bv160narration_v3_uranus_bigtts", "Hugo 3.0", "通用", "英语"),
    ("multi_female_bv161_v3_uranus_bigtts", "Clara 3.0", "通用", "英语"),
    ("multi_female_bv161dialogue_v3_uranus_bigtts", "Sylvia 3.0", "通用", "英语"),
    ("multi_female_bv161narration_v3_uranus_bigtts", "Celeste 3.0", "通用", "英语"),
    ("multi_female_bv164_v3_uranus_bigtts", "Crew 3.0", "通用", "英语"),
    ("multi_male_bv164dialogue_v3_uranus_bigtts", "Elian 3.0", "通用", "英语"),
    ("multi_male_bv164narration_v3_uranus_bigtts", "Ronan 3.0", "通用", "英语"),
    ("multi_female_cesna_v3_uranus_bigtts", "Cesna 3.0", "通用", "英语"),
    ("multi_female_f20_v3_uranus_bigtts", "Chloe 3.0", "通用", "英语"),
    ("multi_male_han_v3_uranus_bigtts", "Han 3.0", "通用", "英语"),
    ("multi_male_ikbal_v3_uranus_bigtts", "Ikbal 3.0", "通用", "英语"),
    ("multi_male_m08_v3_uranus_bigtts", "Kyle 3.0", "通用", "英语"),
    ("multi_female_phulia_v3_uranus_bigtts", "Phulia 3.0", "通用", "英语"),
    ("multi_female_prisma_v3_uranus_bigtts", "Prisma 3.0", "通用", "英语"),
    ("multi_male_enzo_v3_uranus_bigtts", "Enzo 3.0", "通用", "英语"),
    ("multi_male_luca_v3_uranus_bigtts", "Luca 3.0", "通用", "英语"),
    ("multi_female_bv024_v3_uranus_bigtts", "Bonnie 3.0", "通用", "英语"),
    ("multi_female_bv520_v3_uranus_bigtts", "Poppy 3.0", "通用", "英语"),
    ("multi_female_bv521_v3_uranus_bigtts", "Aoi 3.0", "通用", "英语"),
    ("multi_female_bv522_v3_uranus_bigtts", "Hana 3.0", "通用", "英语"),
    ("multi_female_bv523_v3_uranus_bigtts", "Lily 3.0", "通用", "英语"),
    ("multi_male_bv524_v3_uranus_bigtts", "Ken 3.0", "通用", "英语"),
    ("multi_female_minimi_v3_uranus_bigtts", "Minimi 3.0", "通用", "英语"),
    ("multi_female_shirou_v3_uranus_bigtts", "Shirou 3.0", "通用", "英语"),
    ("multi_male_yusuke_v3_uranus_bigtts", "Yusuke 3.0", "通用", "英语"),
    ("multi_male_bv545_v3_uranus_bigtts", "Jay 3.0", "通用", "英语"),
    ("multi_female_bv546_v3_uranus_bigtts", "Momo 3.0", "通用", "英语"),
    ("multi_male_m03_v3_uranus_bigtts", "Minho 3.0", "通用", "英语"),
    ("multi_male_shane_v3_uranus_bigtts", "Shane 3.0", "通用", "英语"),
    ("multi_male_ham_v3_uranus_bigtts", "Ham 3.0", "通用", "英语"),
    ("multi_male_hazeem_v3_uranus_bigtts", "Hazeem 3.0", "通用", "英语"),
    ("multi_male_naim_v3_uranus_bigtts", "Naim 3.0", "通用", "英语"),
    ("multi_female_qis_v3_uranus_bigtts", "Qis 3.0", "通用", "英语"),
    ("multi_female_bv065_v3_uranus_bigtts", "Irene 3.0", "通用", "英语"),
    ("multi_male_bv165dialogue_v3_uranus_bigtts", "Diego 3.0", "通用", "英语"),
    ("multi_male_bv165narrator_v3_uranus_bigtts", "Marcos 3.0", "通用", "英语"),
    ("multi_female_bv166dialogue_v3_uranus_bigtts", "Lucy 3.0", "通用", "英语"),
    ("multi_female_bv166emotion_v3_uranus_bigtts", "Rosa 3.0", "通用", "英语"),
    ("multi_female_bv166narrator_v3_uranus_bigtts", "Freya 3.0", "通用", "英语"),
    ("multi_male_felipe_v3_uranus_bigtts", "Felipe 3.0", "通用", "英语"),
    ("multi_male_ht_mx_m012_v3_uranus_bigtts", "Derek 3.0", "通用", "英语"),
    ("multi_female_leslie_v3_uranus_bigtts", "Leslie 3.0", "通用", "英语"),
    ("multi_male_marcelo_v3_uranus_bigtts", "Marcelo 3.0", "通用", "英语"),
    ("multi_male_migu_v3_uranus_bigtts", "Migu 3.0", "通用", "英语"),
    ("multi_male_bv172_v3_uranus_bigtts", "Sam 3.0", "通用", "英语"),
    ("multi_male_bv172dialogue_v3_uranus_bigtts", "Walter 3.0", "通用", "英语"),
    ("multi_male_bv172emotion_v3_uranus_bigtts", "Vincent 3.0", "通用", "英语"),
    ("multi_male_bv172narrator_v3_uranus_bigtts", "Miles 3.0", "通用", "英语"),
    ("multi_female_bv173dialogue_v3_uranus_bigtts", "Elena 3.0", "通用", "英语"),
    ("multi_female_bv173emotion_v3_uranus_bigtts", "Lola 3.0", "通用", "英语"),
    ("multi_female_bv173narrator_v3_uranus_bigtts", "Emma 3.0", "通用", "英语"),
    ("multi_female_bv530_v3_uranus_bigtts", "Sofia 3.0", "通用", "英语"),
    ("multi_male_bv531_v3_uranus_bigtts", "Arthur 3.0", "通用", "英语"),
    ("multi_female_mari_v3_uranus_bigtts", "Mari 3.0", "通用", "英语"),
    ("multi_male_martins_v3_uranus_bigtts", "Toby 3.0", "通用", "英语"),
    ("multi_male_rael_v3_uranus_bigtts", "Rael 3.0", "通用", "英语"),
    ("multi_female_af07_v3_uranus_bigtts", "Amelia 3.0", "通用", "英语"),
    ("multi_female_irinae_v3_uranus_bigtts", "Irinae 3.0", "通用", "英语"),
    ("multi_male_pavel_v3_uranus_bigtts", "Pavel 3.0", "通用", "英语"),
    ("multi_male_vlad_v3_uranus_bigtts", "Silas 3.0", "通用", "英语"),
    ("multi_female_sophie_v3_uranus_bigtts", "Ksenia 3.0", "通用", "英语"),
    ("multi_male_angpao_v3_uranus_bigtts", "Angpao 3.0", "通用", "英语"),
    ("multi_female_bv568_angry_v3_uranus_bigtts", "Valeria 3.0", "通用", "英语"),
    ("multi_female_bv568_fear_v3_uranus_bigtts", "Iris 3.0", "通用", "英语"),
    ("multi_female_bv568_happy_v3_uranus_bigtts", "Zara 3.0", "通用", "英语"),
    ("multi_female_bv568_hate_v3_uranus_bigtts", "Valentina 3.0", "通用", "英语"),
    ("multi_female_bv568_neutral_v3_uranus_bigtts", "Mildred 3.0", "通用", "英语"),
    ("multi_female_bv568_sad_v3_uranus_bigtts", "Lydia 3.0", "通用", "英语"),
    ("multi_female_bv568_suprise_v3_uranus_bigtts", "Phoebe 3.0", "通用", "英语"),
    ("multi_female_cake_v3_uranus_bigtts", "Cake 3.0", "通用", "英语"),
    ("multi_female_elle_v3_uranus_bigtts", "Elle 3.0", "通用", "英语"),
    ("multi_male_paran_v3_uranus_bigtts", "Paran 3.0", "通用", "英语"),
    ("multi_female_annika_v3_uranus_bigtts", "Annika 3.0", "通用", "英语"),
    ("multi_male_ed_v3_uranus_bigtts", "Ed 3.0", "通用", "中文"),
    ("multi_female_hervie_v3_uranus_bigtts", "Hervie 3.0", "通用", "英语"),
    ("multi_female_hong_v3_uranus_bigtts", "Hong 3.0", "通用", "英语"),
    ("multi_female_ling_v3_uranus_bigtts", "Ling 3.0", "通用", "英语"),
    ("multi_female_linh_v3_uranus_bigtts", "Linh 3.0", "通用", "英语"),
    ("multi_female_partner_v3_uranus_bigtts", "Partner 3.0", "通用", "英语"),
    ("multi_female_ruan_v3_uranus_bigtts", "Ruan 3.0", "通用", "英语"),
    ("multi_female_wu_v3_uranus_bigtts", "Wu 3.0", "通用", "中文"),
    ("multi_male_wumg_v3_uranus_bigtts", "Wumg 3.0", "通用", "英语"),
    ("multi_male_aojiaobazong_v3_uranus_bigtts", "傲娇霸总 3.0", "通用", "中文"),
    ("multi_female_cancan_v3_uranus_bigtts", "知性灿灿 3.0", "通用", "中文"),
    ("multi_male_dayi_v3_uranus_bigtts", "大壹 3.0", "通用", "中文"),
    ("multi_male_dongfanghaoran_v3_uranus_bigtts", "东方浩然 3.0", "通用", "中文"),
    ("multi_male_fanjuanqingnian_v3_uranus_bigtts", "反卷青年 3.0", "通用", "中文"),
    ("multi_female_gaolengyujie_v3_uranus_bigtts", "高冷御姐 3.0", "通用", "中文"),
    ("multi_female_gufengshaoyu_v3_uranus_bigtts", "古风少御 3.0", "通用", "中文"),
    ("multi_male_huolixiaoge_v3_uranus_bigtts", "活力小哥 3.0", "通用", "中文"),
    ("multi_male_jieshuoxiaoming_v3_uranus_bigtts", "解说小明 3.0", "通用", "中文"),
    ("multi_female_jitangnv_v3_uranus_bigtts", "鸡汤女 3.0", "通用", "中文"),
    ("multi_female_kailangjiejie_v3_uranus_bigtts", "开朗姐姐 3.0", "通用", "中文"),
    ("multi_female_kefunvsheng_v3_uranus_bigtts", "暖阳女声 3.0", "客服", "中文"),
    ("multi_male_lanyinmianbao_v3_uranus_bigtts", "懒音绵宝 3.0", "通用", "中文"),
    ("multi_male_liangsangmengzai_v3_uranus_bigtts", "亮嗓萌仔 3.0", "通用", "中文"),
    ("multi_male_linjiananhai_v3_uranus_bigtts", "邻家男孩 3.0", "通用", "中文"),
    ("multi_female_linjianvhai_v3_uranus_bigtts", "邻家女孩 3.0", "通用", "中文"),
    ("multi_female_liuchangnv_v3_uranus_bigtts", "流畅女声 3.0", "通用", "中文"),
    ("multi_male_liufei2_v3_uranus_bigtts", "刘飞 3.0", "通用", "中文"),
    ("multi_female_meilinvyou_v3_uranus_bigtts", "魅力女友 3.0", "通用", "中文"),
    ("multi_female_mengyatou_v3_uranus_bigtts", "萌丫头 3.0", "通用", "中文"),
    ("multi_female_qiaopinv_v3_uranus_bigtts", "俏皮女声 3.0", "视频配音", "中文"),
    ("multi_female_qingchezizi_v3_uranus_bigtts", "清澈梓梓 3.0", "通用", "中文"),
    ("multi_female_qingxinnvsheng_v3_uranus_bigtts", "清新女声 3.0", "通用", "中文"),
    ("multi_female_roumeinvyou_v3_uranus_bigtts", "柔美女友 3.0", "通用", "中文"),
    ("multi_male_ruyayichen_v3_uranus_bigtts", "儒雅逸辰 3.0", "通用", "中文"),
    ("multi_female_sajiaoxuemei_v3_uranus_bigtts", "撒娇学妹 3.0", "通用", "中文"),
    ("multi_female_shaoergushi_v3_uranus_bigtts", "少儿故事 3.0", "有声阅读", "中文"),
    ("multi_male_shaonianzixin_v3_uranus_bigtts", "少年梓辛/Brayan 3.0", "通用", "中文"),
    ("multi_male_shenyeboke_v3_uranus_bigtts", "深夜播客 3.0", "有声阅读", "中文"),
    ("multi_female_shuangkuaisisi_v3_uranus_bigtts", "爽快思思 3.0", "通用", "中文"),
    ("multi_female_zh_sophie_v3_uranus_bigtts", "魅力苏菲 3.0", "通用", "中文"),
    ("multi_male_sunwukong_v3_uranus_bigtts", "猴哥 3.0", "视频配音", "中文"),
    ("multi_male_tiancaitongsheng_v3_uranus_bigtts", "天才童声 3.0", "通用", "中文"),
    ("multi_female_tianmeitaozi_v3_uranus_bigtts", "甜美桃子 3.0", "通用", "中文"),
    ("multi_female_tianmeixiaoyuan_v3_uranus_bigtts", "甜美小源 3.0", "通用", "中文"),
    ("multi_female_tianmeiyueyue_v3_uranus_bigtts", "甜美悦悦 3.0", "通用", "中文"),
    ("multi_female_tiexinnvsheng_v3_uranus_bigtts", "贴心女声 3.0", "通用", "中文"),
    ("multi_male_wennuanahu_v3_uranus_bigtts", "温暖阿虎 3.0", "通用", "中文"),
    ("multi_female_wenroumama_v3_uranus_bigtts", "温柔妈妈 3.0", "通用", "中文"),
    ("multi_male_wenrouxiaoge_v3_uranus_bigtts", "温柔小哥 3.0", "通用", "中文"),
    ("multi_female_wenrouxiaoya_v3_uranus_bigtts", "温柔小雅 3.0", "通用", "中文"),
    ("multi_female_xiaoxue_v3_uranus_bigtts", "儿童绘本 3.0", "有声阅读", "中文"),
    ("multi_female_xinlingjitang_v3_uranus_bigtts", "心灵鸡汤 3.0", "通用", "中文"),
    ("multi_male_yangguangqingnian_v3_uranus_bigtts", "阳光青年 3.0", "通用", "中文"),
    ("multi_female_yingyujiaoxue_v3_uranus_bigtts", "Tina老师 3.0", "教学", "中文"),
    ("multi_male_yuanboxiaoshu_v3_uranus_bigtts", "渊博小叔 3.0", "通用", "中文"),
    ("multi_female_zhixingnv_v3_uranus_bigtts", "知性女声 3.0", "通用", "中文"),
    ("multi_female_yingxiaokefu_xiaonan_v3_uranus_bigtts", "营销小楠 3.0", "客服", "中文"),
    ("multi_female_jietingkefu_wanjun_v3_uranus_bigtts", "客服婉君 3.0", "客服", "中文"),
    ("multi_female_wenroucuishou_lingling_v3_uranus_bigtts", "外呼凌凌 3.0", "客服", "中文"),
    ("multi_female_huoliyingxiao_nv_v3_uranus_bigtts", "活力小满 3.0", "客服", "中文"),
    ("multi_male_ryanukaudiobook_v3_uranus_bigtts", "Declan 3.0", "通用", "英语"),
    ("multi_male_jamaukaudiobook_v3_uranus_bigtts", "Alistair 3.0", "通用", "英语"),
    ("multi_female_stokieukaudiobook_v3_uranus_bigtts", "Elspeth 3.0", "通用", "英语"),
    ("multi_female_authoritative_britishukaudiobook_v3_uranus_bigtts", "Harriet 3.0", "通用", "英语"),
    ("multi_male_andyukaudiobook_v3_uranus_bigtts", "Barnaby 3.0", "通用", "英语"),
    ("multi_female_csrihab_v3_uranus_bigtts", "Rania 3.0", "通用", "英语"),
    ("multi_female_cs612_v3_uranus_bigtts", "Yasmin 3.0", "通用", "英语"),
    ("multi_male_ducdung_v3_uranus_bigtts", "Khoa 3.0", "通用", "英语"),
    ("multi_male_audiobookmale602_v3_uranus_bigtts", "Anton 3.0", "通用", "英语"),
    ("multi_female_emoserafima_v3_uranus_bigtts", "Vera 3.0", "通用", "英语"),
    ("multi_male_audiobookbrazilianportuguesemalevoice_v3_uranus_bigtts", "Thiago 3.0", "通用", "英语"),
    ("multi_female_audiobooknancy_v3_uranus_bigtts", "Nancy 3.0", "通用", "英语"),
    ("multi_female_audiobookmary_v3_uranus_bigtts", "Mary 3.0", "通用", "英语"),
    ("multi_female_audiobookkaren_v3_uranus_bigtts", "Karen 3.0", "通用", "英语"),
    ("multi_male_audiobooksamuel_v3_uranus_bigtts", "Samuel 3.0", "通用", "英语"),
    ("multi_female_edunoemiprado_v3_uranus_bigtts", "Rosario 3.0", "通用", "英语"),
    ("multi_female_educationalinstitution4_v3_uranus_bigtts", "Itzel 3.0", "通用", "英语"),
    ("multi_male_cs1264_v3_uranus_bigtts", "Joaquin 3.0", "通用", "英语"),
    ("multi_male_cs37_v3_uranus_bigtts", "Cesar 3.0", "通用", "英语"),
    ("multi_male_csmale301_v3_uranus_bigtts", "Gustavo 3.0", "通用", "英语"),
    ("multi_female_assistantnoemiprado_v3_uranus_bigtts", "Mariana 3.0", "通用", "英语"),
    ("multi_female_feiyiban_female501_malay_cellcente_v3_uranus_bigtts", "Malay 3.0", "通用", "英语"),
    ("multi_male_audiobookhasrul_v3_uranus_bigtts", "Hasrul 3.0", "通用", "英语"),
    ("multi_female_audiobookshiilla_v3_uranus_bigtts", "Shiilla 3.0", "通用", "英语"),
    ("multi_female_audiobookbasira_v3_uranus_bigtts", "Asira 3.0", "通用", "英语"),
    ("multi_female_audiobookmiae_v3_uranus_bigtts", "Miae 3.0", "通用", "英语"),
    ("multi_female_eduling_v3_uranus_bigtts", "Yeonhee 3.0", "通用", "英语"),
    ("multi_female_callcenteraudition_v3_uranus_bigtts", "Nari 3.0", "通用", "英语"),
    ("multi_female_csfemale411_v3_uranus_bigtts", "Haneul 3.0", "通用", "英语"),
    ("multi_female_audiobooknanrii_v3_uranus_bigtts", "Nanri 3.0", "通用", "英语"),
    ("multi_female_eduayum_v3_uranus_bigtts", "Ayumi 3.0", "通用", "英语"),
    ("multi_female_audiobookwahyu_v3_uranus_bigtts", "Wahyu 3.0", "通用", "英语"),
    ("multi_female_audiobooketta_v3_uranus_bigtts", "Etta 3.0", "通用", "英语"),
    ("multi_female_keziaoktaviana_v3_uranus_bigtts", "Kezia 3.0", "通用", "英语"),
    ("multi_female_triwahyuni_v3_uranus_bigtts", "Wahyuni 3.0", "通用", "英语"),
    ("multi_female_newscarin_v3_uranus_bigtts", "Cahaya 3.0", "通用", "英语"),
    ("multi_male_cschris_v3_uranus_bigtts", "Krisna 3.0", "通用", "英语"),
    ("multi_female_csfera_v3_uranus_bigtts", "Fera 3.0", "通用", "英语"),
    ("multi_female_csrosida_v3_uranus_bigtts", "Rosida 3.0", "通用", "英语"),
    ("multi_female_livenoemiprado_v3_uranus_bigtts", "Pilar 3.0", "通用", "英语"),
    ("multi_female_audiobookkalacarela_v3_uranus_bigtts", "Rocio 3.0", "通用", "英语"),
    ("multi_male_audiobookangel_v3_uranus_bigtts", "Gabriel 3.0", "通用", "英语"),
    ("multi_female_es_edunoemiprado_v3_uranus_bigtts", "Beatriz 3.0", "通用", "英语"),
    ("multi_female_assistantkalacarela_v3_uranus_bigtts", "Carmen 3.0", "通用", "英语"),
    ("multi_female_livejadereese_v3_uranus_bigtts", "Selina 3.0", "通用", "英语"),
    ("multi_male_audiobookwayne_v3_uranus_bigtts", "Wayne 3.0", "通用", "英语"),
    ("multi_male_newsrobertclinton_v3_uranus_bigtts", "Nigel 3.0", "通用", "英语"),
    ("multi_male_eduwayne_v3_uranus_bigtts", "Rupert 3.0", "通用", "英语"),
    ("multi_female_assistantcharlottepallas_v3_uranus_bigtts", "Imogen 3.0", "通用", "英语"),
    ("multi_female_audiobookjessica_v3_uranus_bigtts", "Jessica 3.0", "通用", "英语"),
    ("multi_female_cantonesefemalevoicedb_4_v3_uranus_bigtts", "粤语小洁 3.0", "通用", "中文"),
    ("multi_male_cantonesemalevoicedb_3_v3_uranus_bigtts", "粤语小滨 3.0", "趣味口音", "粤语"),
    ("multi_female_sichuandialectfemalevoicedb_3_v3_uranus_bigtts", "安逸川妹 3.0", "趣味口音", "四川话"),
    ("multi_female_henandialectfemalevoicedb_1_v3_uranus_bigtts", "豫州小妮 3.0", "通用", "中文"),
    ("multi_female_changshadialectfemalevoicedb_1_v3_uranus_bigtts", "长沙小湘 3.0", "趣味口音", "长沙话"),
    ("multi_female_daniadenise_v3_uranus_bigtts", "Daphne 3.0", "通用", "英语"),
    ("multi_male_vadim_v3_uranus_bigtts", "Vadim 3.0", "通用", "英语"),
    ("multi_female_shannon_v3_uranus_bigtts", "Shannon 3.0", "通用", "英语"),
    ("multi_female_tina_v3_uranus_bigtts", "Alice 3.0", "通用", "英语"),
    ("multi_male_kiminhwan_v3_uranus_bigtts", "In-hwan 3.0", "通用", "英语"),
    ("multi_male_san_v3_uranus_bigtts", "Duc 3.0", "通用", "英语"),
    ("multi_male_emohamoo_v3_uranus_bigtts", "Karim 3.0", "通用", "英语"),
    ("multi_female_rmya_v3_uranus_bigtts", "Rmya 3.0", "通用", "英语"),
    ("multi_male_eduardo-s_v3_uranus_bigtts", "Rafael 3.0", "通用", "英语"),
    ("multi_female_mich_v3_uranus_bigtts", "Bruna 3.0", "通用", "英语"),
    ("multi_female_annie_v3_uranus_bigtts", "Annie 3.0", "通用", "英语"),
    ("multi_female_emosammy_v3_uranus_bigtts", "Ingrid 3.0", "通用", "英语"),
    ("multi_female_eduannie_v3_uranus_bigtts", "Anke 3.0", "通用", "英语"),
    ("multi_female_audiobooksammy_v3_uranus_bigtts", "Sammy 3.0", "通用", "英语"),
    ("multi_female_emosarah_v3_uranus_bigtts", "Naomi 3.0", "通用", "英语"),
    ("multi_male_emompho_v3_uranus_bigtts", "Mpho 3.0", "通用", "英语"),
    ("multi_male_edureagan_v3_uranus_bigtts", "Reagan 3.0", "通用", "英语"),
    ("multi_male_csben_v3_uranus_bigtts", "Callum 3.0", "通用", "英语"),
    ("multi_male_csandycross_v3_uranus_bigtts", "Alfie 3.0", "通用", "英语"),
    ("multi_female_doris_v3_uranus_bigtts", "Doris 3.0", "通用", "英语"),
    ("multi_male_audiobookrobertm_v3_uranus_bigtts", "Spencer 3.0", "通用", "英语"),
    ("multi_male_audiobooknickpitchup_v3_uranus_bigtts", "Grant 3.0", "通用", "英语"),
    ("multi_male_audiobookjeremy_v3_uranus_bigtts", "Dean 3.0", "通用", "英语"),
    ("multi_male_audiobookchristo_v3_uranus_bigtts", "Simon 3.0", "通用", "英语"),
    ("multi_male_audiobookakellostone_v3_uranus_bigtts", "Roman 3.0", "通用", "英语"),
    ("multi_male_audiobook207_v3_uranus_bigtts", "Desmond 3.0", "通用", "英语"),
    ("multi_male_glen_v3_uranus_bigtts", "Theo 3.0", "通用", "英语"),
    ("multi_male_hen_v3_uranus_bigtts", "Wesley 3.0", "通用", "英语"),
    ("multi_male_jama_v3_uranus_bigtts", "Jama 3.0", "通用", "英语"),
    ("multi_female_kate_v3_uranus_bigtts", "Kate 3.0", "通用", "英语"),
    ("multi_male_adnick_v3_uranus_bigtts", "Colin 3.0", "通用", "英语"),
    ("multi_male_adjeremy_v3_uranus_bigtts", "Gavin 3.0", "通用", "英语"),
    ("multi_female_wens_v3_uranus_bigtts", "Nora 3.0", "通用", "英语"),
    ("multi_male_assistantrobertclinton_v3_uranus_bigtts", "Elliot 3.0", "通用", "英语"),
    ("multi_male_livesteve_v3_uranus_bigtts", "Mason 3.0", "通用", "英语"),
    ("multi_male_mpho_v3_uranus_bigtts", "Owen 3.0", "通用", "英语"),
    ("multi_female_2000179_v3_uranus_bigtts", "Malena 3.0", "通用", "英语"),
    ("multi_male_narrationsalvad_v3_uranus_bigtts", "Ignacio 3.0", "通用", "英语"),
    ("multi_male_freetalkfrancis_v3_uranus_bigtts", "Pablo 3.0", "通用", "英语"),
    ("multi_male_cssalvad_v3_uranus_bigtts", "Tomas 3.0", "通用", "英语"),
    ("multi_male_audiobooksalvad_v3_uranus_bigtts", "Andres 3.0", "通用", "英语"),
    ("multi_male_audiobookfranciscoalfaro_v3_uranus_bigtts", "Emilio 3.0", "通用", "英语"),
    ("multi_female_assistantmonica_v3_uranus_bigtts", "Paula 3.0", "通用", "英语"),
    ("multi_female_monica_v3_uranus_bigtts", "Lucia 3.0", "通用", "英语"),
    ("multi_male_adsalvad_v3_uranus_bigtts", "Rafa 3.0", "通用", "英语"),
    ("multi_male_adjuancar_v3_uranus_bigtts", "Javier 3.0", "通用", "英语"),
    ("multi_male_adange_v3_uranus_bigtts", "Mateo 3.0", "通用", "英语"),
    ("multi_male_osch_v3_uranus_bigtts", "Nico 3.0", "通用", "英语"),
    ("multi_male_salvador_v3_uranus_bigtts", "Alvaro 3.0", "通用", "英语"),
    ("multi_male_newschrist_v3_uranus_bigtts", "Cedric 3.0", "通用", "英语"),
    ("multi_male_christophe_v3_uranus_bigtts", "Remi 3.0", "通用", "英语"),
    ("multi_male_fr_audiobookchristo_v3_uranus_bigtts", "Laurent 3.0", "通用", "英语"),
    ("multi_male_audiobookadeline_v3_uranus_bigtts", "Julien 3.0", "通用", "英语"),
    ("multi_male_nicolas_v3_uranus_bigtts", "Antoine 3.0", "通用", "英语"),
    ("multi_female_segolene_v3_uranus_bigtts", "Elodie 3.0", "通用", "英语"),
    ("multi_male_tris_v3_uranus_bigtts", "Mathieu 3.0", "通用", "英语"),
    ("multi_female_1000953_v3_uranus_bigtts", "Meera 3.0", "通用", "英语"),
    ("multi_female_2001522_v3_uranus_bigtts", "Hetal 3.0", "通用", "英语"),
    ("multi_female_newsyuli_v3_uranus_bigtts", "Yuli 3.0", "通用", "英语"),
    ("multi_female_newsyet_v3_uranus_bigtts", "Wulan 3.0", "通用", "英语"),
    ("multi_female_newskafidah_v3_uranus_bigtts", "Farida 3.0", "通用", "英语"),
    ("multi_female_emohindunlia_v3_uranus_bigtts", "Lia 3.0", "通用", "英语"),
    ("multi_male_emoendryo_v3_uranus_bigtts", "Andre 3.0", "通用", "英语"),
    ("multi_male_edunasrullah_v3_uranus_bigtts", "Ilham 3.0", "通用", "英语"),
    ("multi_female_cszozane_v3_uranus_bigtts", "Zahra 3.0", "通用", "英语"),
    ("multi_female_csyet_v3_uranus_bigtts", "Yuni 3.0", "通用", "英语"),
    ("multi_female_csvioannisa_v3_uranus_bigtts", "Vio 3.0", "通用", "英语"),
    ("multi_female_csvina_v3_uranus_bigtts", "Vina 3.0", "通用", "英语"),
    ("multi_female_cstita_v3_uranus_bigtts", "Tita 3.0", "通用", "英语"),
    ("multi_female_cesnaft_v3_uranus_bigtts", "Nia 3.0", "通用", "英语"),
    ("multi_female_cesnaoc_v3_uranus_bigtts", "Oca 3.0", "通用", "英语"),
    ("multi_male_cssigit_v3_uranus_bigtts", "Sigit 3.0", "通用", "英语"),
    ("multi_female_csshindy_v3_uranus_bigtts", "Shindy 3.0", "通用", "英语"),
    ("multi_female_csshabrina_v3_uranus_bigtts", "Shabrina 3.0", "通用", "英语"),
    ("multi_female_cssafina_v3_uranus_bigtts", "Safina 3.0", "通用", "英语"),
    ("multi_male_csrohman_v3_uranus_bigtts", "Umar 3.0", "通用", "英语"),
    ("multi_female_csrini_v3_uranus_bigtts", "Rini 3.0", "通用", "英语"),
    ("multi_female_csrina_v3_uranus_bigtts", "Riris 3.0", "通用", "英语"),
    ("multi_female_csputrisyahfitri_v3_uranus_bigtts", "Putri 3.0", "通用", "英语"),
    ("multi_female_cshindun_v3_uranus_bigtts", "Hindun 3.0", "通用", "英语"),
    ("multi_male_csdimas_v3_uranus_bigtts", "Aditya 3.0", "通用", "英语"),
    ("multi_female_csdhara_v3_uranus_bigtts", "Dhara 3.0", "通用", "英语"),
    ("multi_female_csdewy_v3_uranus_bigtts", "Indah 3.0", "通用", "英语"),
    ("multi_female_cscitra_v3_uranus_bigtts", "Sari 3.0", "通用", "英语"),
    ("multi_female_csbellatrix_v3_uranus_bigtts", "Bella 3.0", "通用", "英语"),
    ("multi_female_csannisaartij_v3_uranus_bigtts", "Annisa 3.0", "通用", "英语"),
    ("multi_female_csagma_v3_uranus_bigtts", "Mega 3.0", "通用", "英语"),
    ("multi_female_audiobooktias_v3_uranus_bigtts", "Ratna 3.0", "通用", "英语"),
    ("multi_female_audiobookstefanis_v3_uranus_bigtts", "Stefani 3.0", "通用", "英语"),
    ("multi_female_audiobooksiti_v3_uranus_bigtts", "Siti 3.0", "通用", "英语"),
    ("multi_female_audiobooksherly_v3_uranus_bigtts", "Melati 3.0", "通用", "英语"),
    ("multi_female_audiobooksabila_v3_uranus_bigtts", "Sabila 3.0", "通用", "英语"),
    ("multi_female_audiobooknurulhasanah_v3_uranus_bigtts", "Sri 3.0", "通用", "英语"),
    ("multi_male_audiobookferrysanjaya_v3_uranus_bigtts", "Yudi 3.0", "通用", "英语"),
    ("multi_female_audiobookdivana_v3_uranus_bigtts", "Kirana 3.0", "通用", "英语"),
    ("multi_male_audiobookdimas_v3_uranus_bigtts", "Hendra 3.0", "通用", "英语"),
    ("multi_male_audiobookazrulakmal_v3_uranus_bigtts", "Fajar 3.0", "通用", "英语"),
    ("multi_female_audiobookauliya_v3_uranus_bigtts", "Nabila 3.0", "通用", "英语"),
    ("multi_female_audiobookanggi_v3_uranus_bigtts", "Gita 3.0", "通用", "英语"),
    ("multi_male_audiobookalvinr_v3_uranus_bigtts", "Bima 3.0", "通用", "英语"),
    ("multi_female_audiobookaisyah_v3_uranus_bigtts", "Lestari 3.0", "通用", "英语"),
    ("multi_male_ikhwan_v3_uranus_bigtts", "Arif 3.0", "通用", "英语"),
    ("multi_male_assistantsigit_v3_uranus_bigtts", "Adi 3.0", "通用", "英语"),
    ("multi_male_putra_v3_uranus_bigtts", "Rizky 3.0", "通用", "英语"),
    ("multi_female_rahayu_v3_uranus_bigtts", "Dewi 3.0", "通用", "英语"),
    ("multi_female_sita_v3_uranus_bigtts", "Citra 3.0", "通用", "英语"),
    ("multi_male_vito_v3_uranus_bigtts", "Bayu 3.0", "通用", "英语"),
    ("multi_female_yet_v3_uranus_bigtts", "Ayu 3.0", "通用", "英语"),
    ("multi_male_enzoaudiobook_v3_uranus_bigtts", "Lorenzo 3.0", "通用", "英语"),
    ("multi_male_audiobook103_v3_uranus_bigtts", "Matteo 3.0", "通用", "英语"),
    ("multi_female_newsreni_v3_uranus_bigtts", "Miharu 3.0", "通用", "英语"),
    ("multi_female_newsmack_v3_uranus_bigtts", "Reiko 3.0", "通用", "英语"),
    ("multi_female_newserikoh_v3_uranus_bigtts", "Yuko 3.0", "通用", "英语"),
    ("multi_female_liveryanyutarooka_v3_uranus_bigtts", "Tomomi 3.0", "通用", "英语"),
    ("multi_female_livereni_v3_uranus_bigtts", "Nanami 3.0", "通用", "英语"),
    ("multi_female_livemaika_v3_uranus_bigtts", "Mei 3.0", "通用", "英语"),
    ("multi_female_freetalkreni_v3_uranus_bigtts", "Hinata 3.0", "通用", "英语"),
    ("multi_female_freetalkjunko_v3_uranus_bigtts", "Ami 3.0", "通用", "英语"),
    ("multi_female_freetalkerikoh_v3_uranus_bigtts", "Sakura 3.0", "通用", "英语"),
    ("multi_male_emoyusuk_v3_uranus_bigtts", "Yosuke 3.0", "通用", "英语"),
    ("multi_male_emoyus_v3_uranus_bigtts", "Kaito 3.0", "通用", "英语"),
    ("multi_male_emoryanyutarooka_v3_uranus_bigtts", "Ryota 3.0", "通用", "英语"),
    ("multi_female_emoreni_v3_uranus_bigtts", "Yuka 3.0", "通用", "英语"),
    ("multi_female_emomaika_v3_uranus_bigtts", "Kanon 3.0", "通用", "英语"),
    ("multi_female_emokokusapitchup_v3_uranus_bigtts", "Moe 3.0", "通用", "英语"),
    ("multi_female_emokokusa_v3_uranus_bigtts", "Nana 3.0", "通用", "英语"),
    ("multi_female_emokeikotaga_v3_uranus_bigtts", "Chiaki 3.0", "通用", "英语"),
    ("multi_male_emokaz_v3_uranus_bigtts", "Yuto 3.0", "通用", "英语"),
    ("multi_female_emoeriko_v3_uranus_bigtts", "Rina 3.0", "通用", "英语"),
    ("multi_female_edureni_v3_uranus_bigtts", "Natsuki 3.0", "通用", "英语"),
    ("multi_female_edumaika_v3_uranus_bigtts", "Mayu 3.0", "通用", "英语"),
    ("multi_female_eduerik_v3_uranus_bigtts", "Kaori 3.0", "通用", "英语"),
    ("multi_male_cskaz_v3_uranus_bigtts", "Shota 3.0", "通用", "英语"),
    ("multi_female_audiobookhayami_v3_uranus_bigtts", "Haruka 3.0", "通用", "英语"),
    ("multi_male_kazuki_v3_uranus_bigtts", "Keita 3.0", "通用", "英语"),
    ("multi_female_assistantmaika_v3_uranus_bigtts", "Mana 3.0", "通用", "英语"),
    ("multi_female_assistanteriko_v3_uranus_bigtts", "Emi 3.0", "通用", "英语"),
    ("multi_male_m1_v3_uranus_bigtts", "Hiro 3.0", "通用", "英语"),
    ("multi_female_mac_v3_uranus_bigtts", "Nao 3.0", "通用", "英语"),
    ("multi_male_maeda_v3_uranus_bigtts", "Maeda 3.0", "通用", "英语"),
    ("multi_male_nanase_v3_uranus_bigtts", "Nanase 3.0", "通用", "英语"),
    ("multi_female_asmrerikoh_v3_uranus_bigtts", "Erikoh 3.0", "通用", "英语"),
    ("multi_female_admaika_v3_uranus_bigtts", "Maika 3.0", "通用", "英语"),
    ("multi_female_adkeikotagawa_v3_uranus_bigtts", "Keikotagawa 3.0", "通用", "英语"),
    ("multi_female_aderikoh_v3_uranus_bigtts", "Saki 3.0", "通用", "英语"),
    ("multi_male_oka_v3_uranus_bigtts", "Oka 3.0", "通用", "英语"),
    ("multi_male_yusu_v3_uranus_bigtts", "Takumi 3.0", "通用", "英语"),
    ("multi_male_yusukec_v3_uranus_bigtts", "Kenta 3.0", "通用", "英语"),
    ("multi_male_cs605_v3_uranus_bigtts", "Jinwoo 3.0", "通用", "英语"),
    ("multi_male_audiobook503_v3_uranus_bigtts", "Seojin 3.0", "通用", "英语"),
    ("multi_female_kangyoo_v3_uranus_bigtts", "Kangyoo 3.0", "通用", "英语"),
    ("multi_male_kyoung_v3_uranus_bigtts", "Kyoung 3.0", "通用", "英语"),
    ("multi_female_lim_v3_uranus_bigtts", "Lim 3.0", "通用", "英语"),
    ("multi_male_sanghee_v3_uranus_bigtts", "Jaeho 3.0", "通用", "英语"),
    ("multi_male_sangheec_v3_uranus_bigtts", "Hyunwoo 3.0", "通用", "英语"),
    ("multi_female_son_v3_uranus_bigtts", "Minji 3.0", "通用", "英语"),
    ("multi_female_sona_v3_uranus_bigtts", "Eunji 3.0", "通用", "英语"),
    ("multi_female_soojeong_v3_uranus_bigtts", "Soyeon 3.0", "通用", "英语"),
    ("multi_female_uje_v3_uranus_bigtts", "Jiwoo 3.0", "通用", "英语"),
    ("multi_male_leon_v3_uranus_bigtts", "Leon 3.0", "通用", "英语"),
    ("multi_female_2002190_v3_uranus_bigtts", "Aditi 3.0", "通用", "英语"),
    ("multi_female_newsqiselias_v3_uranus_bigtts", "Wani 3.0", "通用", "英语"),
    ("multi_male_amry_v3_uranus_bigtts", "Imran 3.0", "通用", "英语"),
    ("multi_female_liveqiselias_v3_uranus_bigtts", "Nadia 3.0", "通用", "英语"),
    ("multi_male_livenaim_v3_uranus_bigtts", "Syafiq 3.0", "通用", "英语"),
    ("multi_female_cssuraya_v3_uranus_bigtts", "Suraya 3.0", "通用", "英语"),
    ("multi_male_csnaim_v3_uranus_bigtts", "Aiman 3.0", "通用", "英语"),
    ("multi_female_audiobooksharon_v3_uranus_bigtts", "Syahira 3.0", "通用", "英语"),
    ("multi_male_hashim_v3_uranus_bigtts", "Hashim 3.0", "通用", "英语"),
    ("multi_female_hl242964_v3_uranus_bigtts", "Aisyah 3.0", "通用", "英语"),
    ("multi_female_hl243228_v3_uranus_bigtts", "Izzah 3.0", "通用", "英语"),
    ("multi_female_hl243650_v3_uranus_bigtts", "Nurul 3.0", "通用", "英语"),
    ("multi_female_hl243793_v3_uranus_bigtts", "Farah 3.0", "通用", "英语"),
    ("multi_male_assistantashim_v3_uranus_bigtts", "Haziq 3.0", "通用", "英语"),
    ("multi_male_assistantnaim_v3_uranus_bigtts", "Amir 3.0", "通用", "英语"),
    ("multi_female_cstania_v3_uranus_bigtts", "Cstania 3.0", "通用", "英语"),
    ("multi_female_audiobooktania_v3_uranus_bigtts", "Renata 3.0", "通用", "英语"),
    ("multi_female_gomez_v3_uranus_bigtts", "Gomez 3.0", "通用", "英语"),
    ("multi_female_ana_v3_uranus_bigtts", "Ana 3.0", "通用", "英语"),
    ("multi_female_maria_v3_uranus_bigtts", "Camila 3.0", "通用", "英语"),
    ("multi_male_newstamer_v3_uranus_bigtts", "Grigori 3.0", "通用", "英语"),
    ("multi_female_liveolena_v3_uranus_bigtts", "Svetlana 3.0", "通用", "英语"),
    ("multi_male_cstamer_v3_uranus_bigtts", "Tamer 3.0", "通用", "英语"),
    ("multi_male_ben_v3_uranus_bigtts", "Ben 3.0", "通用", "英语"),
    ("multi_female_csirina_v3_uranus_bigtts", "Irina 3.0", "通用", "英语"),
    ("multi_female_cs902_v3_uranus_bigtts", "Alina 3.0", "通用", "英语"),
    ("multi_male_audiobooktamerl_v3_uranus_bigtts", "Yuri 3.0", "通用", "英语"),
    ("multi_female_audiobookolen_v3_uranus_bigtts", "Oksana 3.0", "通用", "英语"),
    ("multi_male_m11_v3_uranus_bigtts", "Dmitri 3.0", "通用", "英语"),
    ("multi_female_1000137_v3_uranus_bigtts", "Zawadi 3.0", "通用", "英语"),
    ("multi_female_1000733_v3_uranus_bigtts", "Neema 3.0", "通用", "英语"),
    ("multi_female_2003758_v3_uranus_bigtts", "Zuri 3.0", "通用", "英语"),
    ("multi_female_3012214_v3_uranus_bigtts", "Amani 3.0", "通用", "英语"),
    ("multi_female_1000233_v3_uranus_bigtts", "Kiran 3.0", "通用", "英语"),
    ("multi_female_2001057_v3_uranus_bigtts", "Ananya 3.0", "通用", "英语"),
    ("multi_female_csbusaba_v3_uranus_bigtts", "Csbusaba 3.0", "通用", "英语"),
    ("multi_female_audiobookpraew_v3_uranus_bigtts", "Duang 3.0", "通用", "英语"),
    ("multi_female_audiobookchannap_v3_uranus_bigtts", "Kanya 3.0", "通用", "英语"),
    ("multi_female_assistantchannap_v3_uranus_bigtts", "Pim 3.0", "通用", "英语"),
    ("multi_female_misa_v3_uranus_bigtts", "Misa 3.0", "通用", "英语"),
    ("multi_male_natcha_v3_uranus_bigtts", "Natcha 3.0", "通用", "英语"),
    ("multi_male_nopparat_v3_uranus_bigtts", "Nopparat 3.0", "通用", "英语"),
    ("multi_female_tess_v3_uranus_bigtts", "Tess 3.0", "通用", "英语"),
    ("multi_male_thanakorn_v3_uranus_bigtts", "Chatri 3.0", "通用", "英语"),
    ("multi_female_csjeamafely_v3_uranus_bigtts", "Jeamafely 3.0", "通用", "英语"),
    ("multi_male_jonathan_palad_v3_uranus_bigtts", "Jonathan 3.0", "通用", "英语"),
    ("multi_male_yilmaz_v3_uranus_bigtts", "Yilmaz 3.0", "通用", "英语"),
    ("multi_female_2002083_v3_uranus_bigtts", "Sana 3.0", "通用", "英语"),
    ("multi_female_annie-hue-phung_v3_uranus_bigtts", "Ngoc 3.0", "通用", "英语"),
    ("multi_female_f015-07b_v3_uranus_bigtts", "Trang 3.0", "通用", "英语"),
    ("multi_male_khanh_v3_uranus_bigtts", "Khanh 3.0", "通用", "英语"),
    ("multi_male_m018-10b_v3_uranus_bigtts", "Huy 3.0", "通用", "英语"),
    ("multi_male_phuong_v3_uranus_bigtts", "Phuong 3.0", "通用", "英语"),
]


# ---------------------------------------------------------------------------
# 基础设施
# ---------------------------------------------------------------------------
def get_api_key(cli_key=None):
    """按优先级解析 API Key。"""
    if cli_key:
        return cli_key
    if os.environ.get("DOUBAO_VOICE_API_KEY"):
        return os.environ["DOUBAO_VOICE_API_KEY"]
    cfg = Path(__file__).with_name("config.json")
    if cfg.exists():
        try:
            data = json.loads(cfg.read_text(encoding="utf-8"))
            if data.get("api_key"):
                return data["api_key"]
        except Exception:
            pass
    fail("未找到 API Key。用 --api-key 传入，或设置环境变量 DOUBAO_VOICE_API_KEY，"
         "或在 scripts/config.json 写入 {\"api_key\": \"...\"}")


def new_id():
    return str(uuid.uuid4())


def fail(msg, code=1):
    print("[错误] " + str(msg), file=sys.stderr)
    sys.exit(code)


def http_post(url, body, headers, timeout=60, raw=False):
    """通用 POST，返回 (status, bytes/text)。raw=True 返回字节流。"""
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if not isinstance(body, bytes) else body
    req = urllib.request.Request(url, data=data, method="POST")
    for k, v in headers.items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content = resp.read()
            return resp.status, (content if raw else content.decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def auth_headers(api_key, resource=None, extra=None):
    h = {
        "Content-Type": "application/json",
        "X-Api-Key": api_key,
        "X-Api-Request-Id": new_id(),
    }
    if resource:
        h["X-Api-Resource-Id"] = resource
    if extra:
        h.update(extra)
    return h


def show_json(text):
    """尽量美化 JSON 输出。"""
    try:
        print(json.dumps(json.loads(text), ensure_ascii=False, indent=2))
    except Exception:
        print(text)


# ---------------------------------------------------------------------------
# 1. 语音合成 TTS 3.0
# ---------------------------------------------------------------------------
def cmd_tts(args):
    api_key = get_api_key(args.api_key)
    voice_id = args.voice
    url = f"{VOICE_BASE}/text-to-speech/{urllib.parse.quote(voice_id, safe='')}/streaming"

    body = {
        "text": args.text,
        "model_id": args.model,
    }
    # 关键坑：zh-CN 在部分区域不被接受，默认不传 language_code（auto）
    if args.language and args.language.lower() != "auto":
        body["language_code"] = args.language
    settings = {}
    if args.speed != 1.0:
        settings["speed"] = args.speed
    if args.volume != 1.0:
        settings["volume"] = args.volume
    if args.pitch != 0:
        settings["pitch"] = args.pitch
    if args.instructions:
        settings["instructions"] = args.instructions
    if settings:
        body["voice_settings"] = settings
    out_fmt = {"format": args.format, "sample_rate": args.sample_rate}
    body["output_format"] = out_fmt
    if args.subtitle:
        body["enable_subtitle"] = True
    if args.ssml:
        body.pop("text", None)
        body["ssml"] = args.ssml

    headers = auth_headers(api_key)
    status, text = http_post(url, body, headers, timeout=args.timeout, raw=True)
    if isinstance(text, bytes):
        text = text.decode("utf-8", "replace")

    chunks, subtitles, err = [], [], None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except Exception:
            continue
        kind = ev.get("event")
        if kind == "audio":
            chunks.append(base64.b64decode(ev["audio"]))
        elif kind == "alignment":
            subtitles.append(ev)
        elif kind == "error":
            err = ev.get("error")

    if err:
        fail(f"合成失败：{json.dumps(err, ensure_ascii=False)}")
    if not chunks:
        fail(f"未返回音频。HTTP {status}，响应：{text[:500]}")

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(b"".join(chunks))
    print(f"✅ 音频已保存：{out.resolve()}（{out.stat().st_size} 字节，{len(chunks)} 段）")
    if subtitles:
        sub_path = out.with_suffix(".subtitle.json")
        sub_path.write_text(json.dumps(subtitles, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"✅ 字幕时间戳：{sub_path.resolve()}")


# ---------------------------------------------------------------------------
# 2. 音色库
# ---------------------------------------------------------------------------
def cmd_voices(args):
    rows = VOICES
    kw = (args.search or "").lower()
    scene_kw = (args.scene or "").lower()
    if kw:
        rows = [r for r in rows if kw in r[0].lower() or kw in r[1].lower()]
    if scene_kw:
        rows = [r for r in rows if scene_kw in r[2].lower()]
    if args.json:
        print(json.dumps([{"voice_id": r[0], "name": r[1], "scene": r[2], "lang": r[3]} for r in rows],
                         ensure_ascii=False, indent=2))
        return
    print(f"{'音色ID':<62} {'名称':<12} {'场景':<10} 语种")
    print("-" * 100)
    for vid, name, scene, lang in rows:
        print(f"{vid:<62} {name:<12} {scene:<10} {lang}")
    print(f"\n共 {len(rows)} 个音色。完整列表见 references/voices.md")
    print("提示：账号实际可用音色取决于已开通音色库，调用报 resource mismatched 即未授权。")


# ---------------------------------------------------------------------------
# 3. 语音识别 ASR（录音文件）
# ---------------------------------------------------------------------------
def asr_submit(api_key, url, resource, extra=None):
    body = {"url": url}
    if extra:
        body.update(extra)
    status, text = http_post(f"{OPEN_BASE}/auc/bigmodel/submit", body,
                             auth_headers(api_key, resource), timeout=60)
    return status, text


def asr_query(api_key, task_id, resource):
    body = {"id": task_id}
    status, text = http_post(f"{OPEN_BASE}/auc/bigmodel/query", body,
                             auth_headers(api_key, resource), timeout=60)
    return status, text


def cmd_asr(args):
    api_key = get_api_key(args.api_key)
    resource = RESOURCE["asr2"] if args.model == "2.0" else RESOURCE["asr1"]

    if args.query:
        status, text = asr_query(api_key, args.query, resource)
        show_json(text)
        return

    if not args.url:
        fail("需要 --url 提供可下载的音频地址（录音文件识别为异步任务）")
    status, text = asr_submit(api_key, args.url, resource)
    print(f"[提交] HTTP {status}")
    try:
        obj = json.loads(text)
    except Exception:
        print(text)
        return
    show_json(text)
    task_id = obj.get("id") or obj.get("task_id")
    if not task_id:
        return
    print(f"\n任务ID：{task_id}")
    if args.poll:
        print("轮询结果中（每 5 秒一次，最多 12 分钟）...")
        for i in range(int(args.timeout // 5)):
            time.sleep(5)
            st, res = asr_query(api_key, task_id, resource)
            try:
                r = json.loads(res)
            except Exception:
                print(f"  [{i}] 查询异常：{res[:200]}")
                continue
            code = r.get("code", 0)
            if code == 1000:  # 火山 ASR 完成码
                print("✅ 识别完成：")
                show_json(res)
                if args.output:
                    Path(args.output).write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
                    print(f"结果已保存：{Path(args.output).resolve()}")
                return
            elif code in (1001, 1002):  # 处理中
                print(f"  [{i}] 处理中...")
                continue
            else:
                print(f"  [{i}] 状态 code={code}")
        print("轮询超时，可稍后用 --query 手动查询。")
    else:
        print(f"用 --query {task_id} 查询结果，或提交时加 --poll 自动轮询。")


# ---------------------------------------------------------------------------
# 4. 机器翻译
# ---------------------------------------------------------------------------
def cmd_translate(args):
    api_key = get_api_key(args.api_key)
    texts = list(args.text or [])
    if args.file:
        texts.extend(Path(args.file).read_text(encoding="utf-8").splitlines())
    texts = [t for t in texts if t.strip()]
    if not texts:
        fail("需要 --text 或 --file 提供待翻译文本")
    body = {
        "source_language": args.source,
        "target_language": args.target,
        "text_list": texts,
    }
    status, text = http_post(f"{OPEN_BASE}/machine_translation/matx_translate", body,
                             auth_headers(api_key, RESOURCE["mt"]), timeout=60)
    print(f"[HTTP {status}]")
    show_json(text)


# ---------------------------------------------------------------------------
# 5. 语音播客（SSE）
# ---------------------------------------------------------------------------
def cmd_podcast(args):
    api_key = get_api_key(args.api_key)
    action = args.action
    body = {"action": action}
    if action == 0:
        if args.text:
            body["input_text"] = args.text
        elif args.url:
            body["input_info"] = {"input_url": args.url}
        else:
            fail("action=0（总结生成）需要 --text 或 --url")
    elif action == 3:
        if not args.dialogues:
            fail("action=3（对话合成）需要 --dialogues 指向 JSON 文件：[{\"text\":..,\"speaker\":..}]")
        body["nlp_texts"] = json.loads(Path(args.dialogues).read_text(encoding="utf-8"))
    elif action == 4:
        if not args.topic:
            fail("action=4（话题联网生成）需要 --topic")
        body["prompt_text"] = args.topic

    # 音频输出配置（默认 mp3，便于直接拼接分片）
    audio_cfg = {"format": args.format, "sample_rate": args.sample_rate}
    body["audio_config"] = audio_cfg
    body["use_head_music"] = not args.no_music
    body["return_audio_url"] = True

    headers = auth_headers(api_key, RESOURCE["podcast"], {"Accept": "text/event-stream"})
    req = urllib.request.Request(f"{OPEN_BASE}/podcast/sse",
                                 data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
                                 headers=headers, method="POST")
    print("[播客] 已提交，SSE 流式生成中（event 361=音频分片，363=结束/下载链接）...")
    try:
        with urllib.request.urlopen(req, timeout=args.timeout) as resp:
            print(f"[HTTP {resp.status}] {resp.headers.get('Content-Type','')}")
            audio_chunks, audio_url, digests = [], None, []
            cur_event = None
            for raw in resp:
                line = raw.decode("utf-8", "replace").rstrip("\n")
                if line.startswith("event:"):
                    cur_event = line[6:].strip()
                    continue
                if not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                if payload in ("[DONE]", ""):
                    continue
                try:
                    ev = json.loads(payload)
                except Exception:
                    continue
                # 业务错误
                if ev.get("code") not in (0, 20000000, None):
                    print(f"[事件 {cur_event}] 业务错误：{payload[:400]}")
                    continue
                # 361 = 音频分片（data 为 base64）
                if cur_event == "361" and ev.get("data"):
                    try:
                        audio_chunks.append(base64.b64decode(ev["data"]))
                    except Exception:
                        pass
                # 360 = 轮次开始，记录对话文本
                elif cur_event == "360":
                    p = ev.get("payload", {})
                    if p.get("text"):
                        digests.append(f"[{p.get('speaker','')}] {p['text']}")
                # 363 = 播客结束，含 audio_url
                elif cur_event == "363":
                    meta = ev.get("meta_info") or ev.get("payload", {}).get("meta_info") or {}
                    audio_url = meta.get("audio_url") or ev.get("audio_url")

            out = Path(args.output)
            out.parent.mkdir(parents=True, exist_ok=True)
            if audio_url:
                print(f"\n✅ 音频下载链接（24h有效）：{audio_url}")
            if audio_chunks:
                out.write_bytes(b"".join(audio_chunks))
                print(f"✅ 音频已保存：{out.resolve()}（{out.stat().st_size} 字节，{len(audio_chunks)} 分片）")
            if digests:
                txt = out.with_suffix(".txt")
                txt.write_text("\n".join(digests), encoding="utf-8")
                print(f"✅ 对话文本：{txt.resolve()}")
            if not audio_chunks and not audio_url:
                print("（未捕获到音频，事件流可能已结束；可加 --format pcm 重试）")
    except urllib.error.HTTPError as e:
        print(f"[HTTP {e.code}] {e.read().decode('utf-8', 'replace')[:1000]}")


# ---------------------------------------------------------------------------
# 6. 声音复刻 / 7. 音色设计 / 8. 音色查询
# ---------------------------------------------------------------------------
def diagnose_timbre_error(text):
    """识别复刻类接口的授权错误，给出准确的开通指引。"""
    if "volc.megatts.timbre" in text and "not granted" in text:
        print("\n[诊断] 账号缺少 volc.megatts.timbre（音色服务/音色槽位）资源授权。")
        print("  这通常需要：控制台 → 开通管理 → 开通『声音复刻模型 2.0』后，")
        print("  ★ 再单独开通『音色服务』（后付费音色），或购买预付费音色槽位。")
        print("  注意：API Key 按项目隔离，确认开通的项目与 Key 所属项目一致（默认 default）。")
        print("  官方：https://www.volcengine.com/docs/6561/1167802")
    elif "resource ID is mismatched" in text:
        print("\n[诊断] 55000000 有两种常见成因，请对照：")
        print("  (a) 预付费槽位路径：speaker_id 传空/省略时走这条，报此错=账号下没有可用的")
        print("      预付费复刻音色槽位——需在控制台『声音复刻』下单购买音色槽位。")
        print("  (b) speaker_id 不合法：必须是账号音色库里真实存在的复刻音色 ID（S_ 开头），")
        print("      不能用官方精品音色或瞎编的 ID；后付费音色请用 --custom-name 传自定义名。")
        print("  官方：https://www.volcengine.com/docs/doubao-voice/tone-training-http")


def cmd_voice_clone(args):
    api_key = get_api_key(args.api_key)
    if not args.speaker_id and not args.custom_name:
        fail("需要 --speaker-id（预付费 S_ 音色）或 --custom-name（后付费自定义音色）")
    audio_b64 = base64.b64encode(Path(args.audio).read_bytes()).decode("ascii")
    body = {
        "speaker_id": args.speaker_id or "custom_speaker_id",
        "audio": {"data": audio_b64},
        "language": args.language,
    }
    if args.format:
        body["audio"]["format"] = args.format
    extra = {}
    if args.demo_text:
        extra["demo_text"] = args.demo_text
    if args.text:
        extra["text"] = args.text
    if extra:
        body["extra_params"] = extra
    if args.custom_name:
        body["speaker_id"] = "custom_speaker_id"
        body["custom_speaker_id"] = args.custom_name
    # 官方新版控制台：只需 X-Api-Key + X-Api-Request-Id，不传 X-Api-Resource-Id
    # （多传 seed-icl-2.0 会触发 55000000 resource ID is mismatched）
    status, text = http_post(f"{OPEN_BASE}/tts/voice_clone", body,
                             auth_headers(api_key), timeout=180)
    print(f"[HTTP {status}]")
    show_json(text)
    diagnose_timbre_error(text)
    print("\n注意：首次调用合成接口即视为‘转正’并收取音色槽位费，确认试听满意后再正式合成。")


def cmd_voice_design(args):
    api_key = get_api_key(args.api_key)
    body = {
        "speaker_id": args.speaker_id,
        "text": args.text,
        "prompt": {},
    }
    if args.prompt:
        body["prompt"]["text_prompt"] = args.prompt
    if args.image:
        data = Path(args.image).read_bytes()
        # 官方结构：prompt.image_prompt.image_bytes（嵌套），与 text_prompt 同级但图片优先
        body["prompt"]["image_prompt"] = {
            "image_bytes": base64.b64encode(data).decode("ascii")
        }
    status, text = http_post(f"{VOICE_BASE}/tts/voice_design", body,
                             auth_headers(api_key), timeout=180)
    print(f"[HTTP {status}]")
    show_json(text)
    diagnose_timbre_error(text)
    if "custom speaker id is empty" in text:
        print("\n[诊断] 音色设计接口不支持后付费音色（custom_speaker_id）。")
        print("  官方规定：speaker_id 必须是账号下已购买的 S_ 开头预付费音色 ID，")
        print("  且该音色仍有可设计次数。若只有后付费音色槽位，请先到控制台")
        print("  『开通管理 → 快速购买 → 音色槽位』购买预付费音色后重试。")
        print("  官方：https://www.volcengine.com/docs/6561/2277844")


def cmd_voice_query(args):
    api_key = get_api_key(args.api_key)
    if not args.speaker_id and not args.name:
        fail("需要 --speaker-id 或 --name")
    body = {"speaker_id": args.speaker_id or "custom_speaker_id"}
    if args.name:
        body = {"speaker_id": "custom_speaker_id", "custom_speaker_id": args.name}
    status, text = http_post(f"{VOICE_BASE}/tts/get_voice", body,
                             auth_headers(api_key), timeout=60)
    print(f"[HTTP {status}]")
    show_json(text)
    diagnose_timbre_error(text)


# ---------------------------------------------------------------------------
# 9/10. WebSocket 连通性自检（同传 / 实时语音）
# ---------------------------------------------------------------------------
class MiniWS:
    """极简 WebSocket 客户端（仅标准库），支持文本帧收发与握手鉴权头。"""
    def __init__(self, url, headers, timeout=15):
        u = urllib.parse.urlparse(url)
        self.host, self.port = u.hostname, u.port or (443 if u.scheme == "wss" else 80)
        self.path = u.path + (("?" + u.query) if u.query else "")
        self.sock = socket.create_connection((self.host, self.port), timeout=timeout)
        if u.scheme == "wss":
            ctx = ssl.create_default_context()
            self.sock = ctx.wrap_socket(self.sock, server_hostname=self.host)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (f"GET {self.path} HTTP/1.1\r\n"
               f"Host: {self.host}:{self.port}\r\n"
               f"Upgrade: websocket\r\nConnection: Upgrade\r\n"
               f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n")
        for k, v in headers.items():
            req += f"{k}: {v}\r\n"
        req += "\r\n"
        self.sock.sendall(req.encode("utf-8"))
        resp = b""
        while b"\r\n\r\n" not in resp:
            resp += self.sock.recv(4096)
        self.handshake = resp.decode("utf-8", "replace")
        if "101" not in self.handshake.split("\r\n")[0]:
            raise RuntimeError("握手失败：\n" + self.handshake[:800])

    def send_text(self, text):
        payload = text.encode("utf-8")
        mask = os.urandom(4)
        header = bytearray([0x81])
        n = len(payload)
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126); header += struct.pack("!H", n)
        else:
            header.append(0x80 | 127); header += struct.pack("!Q", n)
        header += mask
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(header) + masked)

    def recv_frame(self, timeout=15):
        self.sock.settimeout(timeout)
        h = self._recv_exact(2)
        opcode = h[0] & 0x0F
        n = h[1] & 0x7F
        if n == 126:
            n = struct.unpack("!H", self._recv_exact(2))[0]
        elif n == 127:
            n = struct.unpack("!Q", self._recv_exact(8))[0]
        payload = self._recv_exact(n)
        return opcode, payload

    def _recv_exact(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise EOFError("连接已关闭")
            buf += chunk
        return buf

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


import socket  # MiniWS 依赖

def cmd_interpreter(args):
    api_key = get_api_key(args.api_key)
    url = args.url or "wss://openspeech.bytedance.com/api/v4/ast/v2/translate"
    headers = {
        "X-Api-Key": api_key,
        "X-Api-Resource-Id": RESOURCE["interpreter"],
        "X-Api-Request-Id": new_id(),
    }
    print(f"[同传] 正在握手 {url} ...")
    try:
        ws = MiniWS(url, headers, timeout=args.timeout)
        print("✅ WebSocket 握手成功，账号已具备同传接入条件。")
        print("提示：同传正式通信使用二进制协议（4 字节头 + protobuf payload），")
        print("需引入官方 protos 与 ast_python_client.zip 示例；本脚本仅做连通性自检。")
        print("官方文档：https://docs.volcengine.com/docs/doubao-voice/simultaneous-interpretation")
        ws.close()
    except Exception as e:
        fail(f"握手失败：{e}")


def cmd_realtime(args):
    api_key = get_api_key(args.api_key)
    voice = getattr(args, "voice", DEFAULT_VOICE)
    # TTS 3.0 WebSocket 双向流：URL 带 voice_id，只需 X-Api-Key，无需 Resource-Id
    url = args.url or f"wss://voice.cn-beijing.volces.com/api/v3/text-to-speech/{urllib.parse.quote(voice, safe='')}/streaming-input"
    headers = {
        "X-Api-Key": api_key,
        "X-Request-Id": new_id(),
    }
    print(f"[实时语音] 正在握手 {url} ...")
    try:
        ws = MiniWS(url, headers, timeout=args.timeout)
        print("✅ WebSocket 握手成功，TTS 3.0 双向流可用。")
        # 发送 init + 一段文本 + close，收音频验证
        init = {
            "event": "init", "session_id": new_id(), "model_id": DEFAULT_MODEL,
            "output_format": {"format": "mp3", "sample_rate": 24000},
        }
        ws.send_text(json.dumps(init, ensure_ascii=False))
        ws.send_text(json.dumps({"event": "text", "content": args.text or "你好，这是实时语音测试"}, ensure_ascii=False))
        ws.send_text(json.dumps({"event": "close"}))
        chunks = []
        deadline = time.time() + args.timeout
        while time.time() < deadline:
            try:
                opcode, payload = ws.recv_frame(timeout=args.timeout)
            except Exception:
                break
            if opcode != 1:
                continue
            try:
                ev = json.loads(payload.decode("utf-8", "replace"))
            except Exception:
                continue
            if ev.get("event") == "audio" and ev.get("audio"):
                chunks.append(base64.b64decode(ev["audio"]))
            elif ev.get("event") == "final" and ev.get("reason", "").endswith("CLOSED"):
                break
        if chunks:
            out = Path(args.output)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b"".join(chunks))
            print(f"✅ 实时合成音频已保存：{out.resolve()}（{out.stat().st_size} 字节）")
        else:
            print("（握手成功但未收到音频，可能需检查音色权限）")
        ws.close()
    except Exception as e:
        fail(f"握手失败：{e}")


# ---------------------------------------------------------------------------
# CLI 组装
# ---------------------------------------------------------------------------
def build_parser():
    p = argparse.ArgumentParser(
        prog="doubao_voice.py",
        description="豆包语音（火山引擎）统一客户端 —— TTS/音色/识别/翻译/播客/复刻/设计/同传",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--api-key", help="API Key（也可用 DOUBAO_VOICE_API_KEY 或 config.json）")
    sub = p.add_subparsers(dest="cmd", required=True)

    # tts
    s = sub.add_parser("tts", help="语音合成 3.0（HTTP 流式，已实测可用）")
    s.add_argument("--text", required=True, help="待合成文本（最长 10000 字）")
    s.add_argument("--ssml", help="SSML 文本，与 --text 互斥")
    s.add_argument("--voice", default=DEFAULT_VOICE, help="音色 ID（默认团子 3.0）")
    s.add_argument("--model", default=DEFAULT_MODEL, help="模型 ID")
    s.add_argument("--language", default="auto", help="语种代码，默认 auto；勿传 zh-CN（部分区域不支持）")
    s.add_argument("--format", default="mp3", choices=["mp3", "pcm", "ogg_opus"])
    s.add_argument("--sample-rate", type=int, default=24000)
    s.add_argument("--speed", type=float, default=1.0)
    s.add_argument("--volume", type=float, default=1.0)
    s.add_argument("--pitch", type=int, default=0)
    s.add_argument("--instructions", nargs="*", help="表达指令，如 温柔自然")
    s.add_argument("--subtitle", action="store_true", help="输出字词级字幕时间戳")
    s.add_argument("--output", default="output.mp3", help="输出音频文件")
    s.add_argument("--timeout", type=int, default=120)
    s.set_defaults(func=cmd_tts)

    # voices
    s = sub.add_parser("voices", help="音色库列表（可搜索）")
    s.add_argument("--search", help="按音色名/ID 关键字搜索")
    s.add_argument("--scene", help="按场景过滤（通用/客服/教学/有声阅读/视频配音/陪聊/趣味口音）")
    s.add_argument("--json", action="store_true", help="JSON 格式输出")
    s.set_defaults(func=cmd_voices)

    # asr
    s = sub.add_parser("asr", help="语音识别（录音文件转写）")
    s.add_argument("--url", help="可下载的音频 URL")
    s.add_argument("--model", default="2.0", choices=["2.0", "1.0"], help="识别模型版本")
    s.add_argument("--query", help="按任务 ID 查询结果")
    s.add_argument("--poll", action="store_true", help="提交后自动轮询结果")
    s.add_argument("--output", help="结果保存路径")
    s.add_argument("--timeout", type=int, default=720)
    s.set_defaults(func=cmd_asr)

    # translate
    s = sub.add_parser("translate", help="机器翻译（文本互译，需开通资源）")
    s.add_argument("--text", nargs="*", help="待翻译文本（可多条）")
    s.add_argument("--file", help="从文件逐行读取文本")
    s.add_argument("--source", default="zh", help="源语言代码，如 zh/en/ja")
    s.add_argument("--target", default="en", help="目标语言代码")
    s.set_defaults(func=cmd_translate)

    # podcast
    s = sub.add_parser("podcast", help="语音播客（文本/网页/话题 → 双人播客）")
    s.add_argument("--action", type=int, default=4, choices=[0, 3, 4],
                    help="0=总结生成 3=对话合成 4=话题联网生成")
    s.add_argument("--text", help="action=0 的原始文本")
    s.add_argument("--url", help="action=0 的网页 URL")
    s.add_argument("--topic", help="action=4 的话题")
    s.add_argument("--dialogues", help="action=3 的对话 JSON 文件")
    s.add_argument("--format", default="mp3", choices=["mp3", "ogg_opus", "pcm", "aac"], help="输出音频格式")
    s.add_argument("--sample-rate", type=int, default=24000, help="采样率 16000/24000/48000")
    s.add_argument("--no-music", action="store_true", help="关闭开头音效")
    s.add_argument("--output", default="podcast.mp3", help="输出音频路径")
    s.add_argument("--timeout", type=int, default=600)
    s.set_defaults(func=cmd_podcast)

    # voice-clone
    s = sub.add_parser("voice-clone", help="声音复刻（上传样本注册音色）")
    s.add_argument("--speaker-id", help="预付费音色ID（S_ 开头，从控制台音色库获取）；后付费音色用 --custom-name")
    s.add_argument("--audio", required=True, help="参考音频文件（wav/mp3 等，≤10MB）")
    s.add_argument("--format", help="音频格式（pcm/m4a 必传）")
    s.add_argument("--text", help="参考文本（提升复刻质量）")
    s.add_argument("--demo-text", help="试听文本（4~300 字）")
    s.add_argument("--language", type=int, default=0, help="语种编号：0中文 1英文 2日语 ...")
    s.add_argument("--custom-name", help="自定义音色名（后付费音色）")
    s.set_defaults(func=cmd_voice_clone)

    # voice-design
    s = sub.add_parser("voice-design", help="音色设计（文字/图片描述生成音色）")
    s.add_argument("--speaker-id", required=True, help="S_ 开头的预付费音色 ID")
    s.add_argument("--text", required=True, help="试听文本（≤300 字）")
    s.add_argument("--prompt", help="文字描述，如‘年轻女性，声音甜美’")
    s.add_argument("--image", help="角色图片（≤10MB）")
    s.set_defaults(func=cmd_voice_design)

    # voice-query
    s = sub.add_parser("voice-query", help="音色查询（训练状态/剩余次数/试听）")
    s.add_argument("--speaker-id", help="复刻音色 ID（S_ 开头）")
    s.add_argument("--name", help="按后付费自定义名称查询")
    s.set_defaults(func=cmd_voice_query)

    # interpreter
    s = sub.add_parser("interpreter", help="同声传译（WebSocket 连通性自检）")
    s.add_argument("--url", help="自定义 WSS 地址")
    s.add_argument("--timeout", type=int, default=15)
    s.set_defaults(func=cmd_interpreter)

    # realtime
    s = sub.add_parser("realtime", help="实时语音 TTS 3.0 双向流（WebSocket）")
    s.add_argument("--text", help="要合成的文本")
    s.add_argument("--voice", default=DEFAULT_VOICE, help="音色 ID")
    s.add_argument("--url", help="自定义 WSS 地址")
    s.add_argument("--output", default="realtime.mp3", help="输出音频")
    s.add_argument("--timeout", type=int, default=60)
    s.set_defaults(func=cmd_realtime)

    return p


def main():
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except KeyboardInterrupt:
        print("\n已取消", file=sys.stderr)
        sys.exit(130)


if __name__ == "__main__":
    main()
