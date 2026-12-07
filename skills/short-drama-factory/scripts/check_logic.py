#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""短剧库逻辑体检（高精度版）
只跑不会误报的几条：
1 否定冲突：文件里同时出现"不咬/不露牙/不凶/不攻击"与"低吼/露牙"
2 数量越界：声明"全片只有 N 只/个/条/张/瓶/块"，正文出现第 N+1 个
3 句数不符：字幕层声明"共 N 句"，实际台词行数不等于 N
4 机位矛盾：同一【机位】段里"固定"与"随…推/移/摇/跟"并存

用法：python check_logic.py [目录]
默认扫 C:\Users\Administrator\Desktop\短剧提示词库
"""
import io, os, re, glob, sys

DEFAULT = r"C:\Users\Administrator\Desktop\短剧提示词库"
Q = r'["“”]'



ACT = re.compile(r"(爬|攀|翻越|跨过|钻过|钻进|塞进)")
SUP = re.compile(r"(踩|抓|扣|撑|贴|扶|接住|抱住|手里|肩上|脚下|膝盖|不悬空|贴平)")


def shots(text):
    """按镜位切块，返回 [(编号, 文本)]"""
    idx = [(m.group(1), m.start()) for m in re.finditer(r"(?m)^镜位\s*(\d+)", text)]
    out = []
    for i, (num, st) in enumerate(idx):
        en = idx[i + 1][1] if i + 1 < len(idx) else len(text)
        out.append((num, text[st:en]))
    return out


def check_support(text):
    """动作没有支撑面/接触点：模型会自己发明过程"""
    w = []
    for num, blk in shots(text):
        body = blk.split("禁止")[0]
        for m in ACT.finditer(body):
            seg = body[max(0, m.start() - 60): m.start() + 60]
            if "全程" in seg:
                continue
            if not SUP.search(seg):
                w.append("镜位%s 写了「%s」却没写踩/抓/扶/接触点（会悬空或长出新物件）" % (num, m.group(1)))
                break
    return w

def lint_text(s):
    w = []
    neg = [x for x in ["不咬", "不露牙", "不凶", "不攻击"] if x in s]
    pos = [x for x in ["低吼", "露牙"] if x in s]
    if neg and pos:
        w.append("否定冲突：" + "/".join(neg) + " 与 " + "/".join(pos) + " 并存（模型会挑软的那条渲染）")
    for m in re.finditer(r"全片只有\s*(\d+)\s*(只|个|条|张|瓶|块)", s):
        lim, unit = int(m.group(1)), m.group(2)
        ks = [int(k) for k in re.findall(r"第\s*(\d+)\s*" + unit, s)]
        if ks and max(ks) > lim:
            w.append("数量越界：声明 %d%s，正文出现第 %d%s" % (lim, unit, max(ks), unit))
    mm = re.search(r"共\s*(\d+)\s*句", s)
    lines = len(re.findall(r"角色[123]：" + Q, s))
    if mm and int(mm.group(1)) != lines:
        w.append("句数不符：字幕层声明 %s 句，实际台词 %d 句" % (mm.group(1), lines))
    w += check_support(s)
    for seg in re.findall(r"【机位】([^\n]*)", s):
        if "固定" in seg and re.search(r"随[^\n]{0,10}(推|移|摇|跟|后拉)", seg):
            w.append("机位矛盾：" + seg[:30])
            break
    return w


def main():
    d = sys.argv[1] if len(sys.argv) > 1 else DEFAULT
    files = [f for f in sorted(glob.glob(os.path.join(d, "*.txt")))
             if not os.path.basename(f).startswith("00_")]
    bad = 0
    for f in files:
        s = io.open(f, encoding="utf-8-sig").read()
        w = lint_text(s)
        if w:
            bad += 1
            print("■ " + os.path.basename(f))
            for x in w:
                print("   - " + x)
    print("扫 %d 部，命中 %d 部" % (len(files), bad))


if __name__ == "__main__":
    main()
