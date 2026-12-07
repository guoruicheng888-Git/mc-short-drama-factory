#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""短剧提示词自检脚本 v1
用法：
  python tools/check_prompt.py "C:\\Users\\Administrator\\Desktop\\短剧提示词库\\xxx.txt"

检查项（任何一项 FAIL 都不许交付）：
  1  首尾强制语在位
  2  必需章节齐全
  3  镜位数量 / 时间连续 / 总时长 30.0 / 单镜 ≤2s（长镜头 3.0、手持 1.5 例外）
  4  台词词数 与 声明词数 一致；句数一致
  5  字幕词序列 = 台词序列（拼写、顺序）
  6  七色循环：首词红、顺序、跨镜不重置、末色与声明一致
  7  禁词：性别/关系/称呼/外貌 类词
  8  禁用旧手法：残影、半透明分身、重影、拖尾
  9  硬参数：8% 字高、50%/76%、70%/82%
 10  夸张点数量与镜位引用
 11  缩写与撇号
"""
import re
import sys
import io

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

COLORS = ["红", "橙", "亮黄", "荧光绿", "青蓝", "亮蓝", "紫"]
COLOR_HEX = {"红": "#FF2D2D", "橙": "#FF8A00", "亮黄": "#FFE600", "荧光绿": "#39FF14",
             "青蓝": "#00E5FF", "亮蓝": "#2D6BFF", "紫": "#B26BFF"}
BANNED = ["妈妈", "爸爸", "女朋友", "男朋友", "老公", "老婆", "儿子", "女儿", "朋友",
          "男", "女", "他", "她"]
BANNED_EXCEPT = ["其他", "其它", "他们", "她们"]  # 先剔除再判
BAD_FX = ["残影", "半透明分身", "重影", "拖尾人形", "分身"]
REQUIRED = ["原创声明", "主要光源锁定", "角色引用", "角色六要素", "表情总则",
            "空间锚点", "道具状态机", "摄影与运镜", "节奏锁定", "表演与情绪张力",
            "语调与配音总则", "夸张点", "时间轴", "字幕样式", "对白节奏",
            "声音设计", "连续性", "最终检查"]


def fail(msgs, tag, detail):
    msgs.append(("FAIL", tag, detail))


def warn(msgs, tag, detail):
    msgs.append(("WARN", tag, detail))


def parse_shots(text):
    pat = re.compile(
        r"^镜位\s*(\d+)(?:–(\d+))?（(\d{2}):(\d{2}(?:\.\d)?)—(\d{2}):(\d{2}(?:\.\d)?)([^）]*)）",
        re.M)
    shots = []
    for m in pat.finditer(text):
        a, b = int(m.group(1)), m.group(2)
        b = int(b) if b else None
        start = int(m.group(3)) * 60 + float(m.group(4))
        end = int(m.group(5)) * 60 + float(m.group(6))
        tag = m.group(7)
        shots.append({"a": a, "b": b, "start": start, "end": end, "tag": tag})
    return shots


def dialogue_lines(text):
    out = []
    for line in text.splitlines():
        s = line.strip()
        m = re.match(r'^角色\d：["“](.+?)["”]', s)
        if m:
            out.append(m.group(1))
    return out


def subtitle_words(text):
    """返回 [(word, color)]，按出现顺序"""
    out = []
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("字幕词："):
            continue
        body = s[len("字幕词："):]
        for seg in body.split("→"):
            seg = seg.strip()
            m = re.match(r"^(.+?)（(.+?)）$", seg)
            if not m:
                continue
            out.append((m.group(1).strip(), m.group(2).strip()))
    return out


def norm_word(w):
    return re.sub(r"[^A-Z0-9']", "", w.upper())


def main():
    if len(sys.argv) < 2:
        print("用法: python tools/check_prompt.py <提示词文件>")
        return 2
    path = sys.argv[1]
    text = io.open(path, encoding="utf-8-sig").read()

    # 自动识别：v3 旧版镜位格式 / v4.0 带标签格式 / v4.1 纯自然段直出格式
    is_v3_shots = bool(re.search(r"(?m)^镜位\s*1（\d{2}:", text))
    is_v40_format = ("【一句话剧情】" in text) or (
        not is_v3_shots and bool(re.search(r"(?m)^1｜0\.0–", text))
    )
    is_v41_format = (not is_v3_shots) and (not is_v40_format)
    if (is_v40_format or is_v41_format) and "--v3" not in sys.argv:
        import os
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import check_v4
        if is_v40_format:
            return check_v4.check_v4_text(text, label=path)
        return check_v4.check_v41_text(text, label=path)

    msgs = []

    # 1 强制语（允许文件头有元信息，但正文必须以强制语开头）
    if "生成视频：现在立刻调用视频生成（Seedance 2.5）" not in text:
        fail(msgs, "首语", "缺少开头强制语")
    if "现在直接调用 Seedance 2.5，立即生成完整30秒视频" not in text:
        fail(msgs, "尾语", "结尾强制语缺失")

    # 2 章节
    for sec in REQUIRED:
        if sec not in text:
            fail(msgs, "章节", "缺少章节：%s" % sec)

    # 3 时间轴
    shots = parse_shots(text)
    if len(shots) < 18:
        fail(msgs, "镜位", "只解析到 %d 个镜位段落" % len(shots))
    else:
        positions = sum(1 + (1 if s["b"] else 0) for s in shots)
        if positions != 20:
            fail(msgs, "镜位", "镜位总数 %d，应为 20" % positions)
        total = 0.0
        prev_end = 0.0
        long_cnt = 0
        hand_cnt = 0
        for s in shots:
            dur = round(s["end"] - s["start"], 2)
            total += dur
            if abs(s["start"] - prev_end) > 0.011:
                fail(msgs, "时间", "镜位 %d 起点 %.2f 与上一镜终点 %.2f 不连续" % (s["a"], s["start"], prev_end))
            prev_end = s["end"]
            if "长镜头" in s["tag"]:
                long_cnt += 1
                if abs(dur - 3.0) > 0.011:
                    fail(msgs, "长镜头", "镜位 %d 长镜头 %.2fs，应为 3.0s" % (s["a"], dur))
            elif "手持" in s["tag"]:
                hand_cnt += 1
                if abs(dur - 1.5) > 0.011:
                    fail(msgs, "手持", "镜位 %d 手持 %.2fs，应为 1.5s" % (s["a"], dur))
            elif dur > 2.001:
                fail(msgs, "时长", "镜位 %d 时长 %.2fs，超过 2s" % (s["a"], dur))
        if abs(total - 30.0) > 0.051:
            fail(msgs, "总时长", "时间轴合计 %.2fs，应为 30.0s" % total)
        if long_cnt != 1:
            fail(msgs, "长镜头", "长镜头 %d 处，应为 1 处（占 2 个镜位）" % long_cnt)
        if hand_cnt != 1:
            fail(msgs, "手持", "手持 %d 处，应为 1 处" % hand_cnt)

    # 4 词数
    lines = dialogue_lines(text)
    words = []
    for ln in lines:
        words += [w.upper() for w in re.findall(r"[A-Za-z0-9']+", ln)]
    m = re.search(r"(\d+)\s*个单词[、,]\s*(\d+)\s*句", text)
    if m:
        if int(m.group(1)) != len(words):
            fail(msgs, "词数", "声明 %s 词，实际台词 %d 词" % (m.group(1), len(words)))
        if int(m.group(2)) != len(lines):
            fail(msgs, "句数", "声明 %s 句，实际台词 %d 句" % (m.group(2), len(lines)))
    else:
        warn(msgs, "词数", "没找到「N 个单词、M 句」的声明")

    # 5 字幕词序列
    subs = subtitle_words(text)
    sub_norm = [norm_word(w) for w, _ in subs]
    if not sub_norm:
        sent = re.findall(r'(?m)^([A-Z][A-Z0-9 ]*)（(红|橙|亮黄|荧光绿|青蓝|亮蓝|紫)）\s*$', text)
        if sent:
            sub_norm = [norm_word(w) for line, _ in sent for w in line.split()]
    if len(sub_norm) != len(words):
        fail(msgs, "字幕", "字幕词 %d 个，台词 %d 词，不一致" % (len(sub_norm), len(words)))
    else:
        for i, (a, b) in enumerate(zip(sub_norm, words)):
            if a != b:
                fail(msgs, "字幕", "第 %d 个字幕词 %s ≠ 台词 %s" % (i + 1, a, b))

    # 6 颜色
    if subs:
        for i, (_, c) in enumerate(subs):
            expect = COLORS[i % 7]
            if c != expect:
                fail(msgs, "颜色", "第 %d 个词 %s 用了 %s，应为 %s" % (i + 1, subs[i][0], c, expect))
        m2 = re.search(r"首词\s*([A-Z0-9]+)\s*(?:用)?(红|橙|亮黄|荧光绿|青蓝|亮蓝|紫)", text)
        if m2 and norm_word(m2.group(1)) != sub_norm[0]:
            fail(msgs, "颜色", "声明首词 %s 与实际首词 %s 不一致" % (m2.group(1), sub_norm[0]))
        m3 = re.search(r"末词\s*([A-Z0-9]+)\s*(?:为)?(红|橙|亮黄|荧光绿|青蓝|亮蓝|紫)", text)
        if m3:
            if norm_word(m3.group(1)) != sub_norm[-1]:
                fail(msgs, "颜色", "声明末词 %s 与实际末词 %s 不一致" % (m3.group(1), sub_norm[-1]))
            if m3.group(2) != subs[-1][1]:
                fail(msgs, "颜色", "声明末词颜色 %s 与实际 %s 不一致" % (m3.group(2), subs[-1][1]))

    # 7 禁词
    scan = text
    for e in BANNED_EXCEPT:
        scan = scan.replace(e, "")
    for w in BANNED:
        if w in scan:
            fail(msgs, "禁词", "出现「%s」：%s" % (w, scan[max(0, scan.find(w) - 12):scan.find(w) + 12].replace("\n", " ")))

    # 8 旧手法
    for w in BAD_FX:
        if w in text:
            fail(msgs, "禁手法", "出现「%s」" % w)

    # 9 硬参数
    for token, tag in [("8%", "字高 8%"), ("76%", "纵向 76%"), ("70%", "顶≥70%"), ("82%", "底≤82%")]:
        if token not in text:
            fail(msgs, "字幕参数", "缺少 %s" % tag)

    # 10 夸张点
    ex = re.findall(r"(\d+)｜镜位\s*([\d–\-]+)", text)
    if len(ex) < 5:
        fail(msgs, "夸张点", "只找到 %d 处夸张点，至少 5 处" % len(ex))
    declared = re.search(r"夸张点（([一二三四五六七八九十]+)处", text)
    if declared:
        cn = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
        n = cn.get(declared.group(1), None)
        if n and n != len(ex):
            fail(msgs, "夸张点", "声明 %d 处，实际 %d 处" % (n, len(ex)))

    # 11 缩写
    for bad in ["Don't", "don't", "can't", "Can't", "won't", "it's", "It's", "I'm", "I've"]:
        if bad in text:
            fail(msgs, "缩写", "出现缩写 %s" % bad)

    # 输出
    # 12 长度与过审用语
    n_chars = len(text)
    if n_chars > 20000:
        fail(msgs, "长度", "全文 %d 字符，超过 20000，平台容易拒；压到 20000 以内" % n_chars)
    SOFT = ["淹没", "埋住", "埋在", "窒息", "喘不过", "挣扎", "掐", "翻倒", "流血", "伤口", "昏迷", "晕倒"]
    for w in SOFT:
        if w in text:
            fail(msgs, "过审", "出现高风险词「%s」，改成中性说法" % w)

    nf = sum(1 for m in msgs if m[0] == "FAIL")
    print("文件：%s" % path)
    print("镜位段落 %d，台词 %d 词 / %d 句，字幕词 %d 个" %
          (len(shots), len(words), len(lines), len(subs)))
    for lvl, tag, detail in msgs:
        print("[%s] %-6s %s" % (lvl, tag, detail))
    print("—" * 40)
    print("结果：%s（FAIL %d 项）" % ("通过" if nf == 0 else "未通过", nf))
    return 0 if nf == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
