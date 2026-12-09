#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""30 秒短剧工厂 v4.1（兼 v4.0）自动校验脚本
用法：
  python scripts/check_v4.py "C:\\Users\\Administrator\\Desktop\\短剧提示词库\\xxx.txt"
"""
import io
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

COLORS = ["红", "橙", "亮黄", "荧光绿", "青蓝", "亮蓝", "紫"]

REQUIRED_TAGS = [
    "【一句话剧情】", "【规格】", "【画风】", "【场景】", "【角色】",
    "【道具】", "【机制】", "【爆款节奏】", "【台词】", "【字幕】",
    "【声音】", "【时间轴】", "【表演】", "【压真人感】"
]

# v4.3 放行自然身份称谓（妈妈/爸爸/哥哥/妹妹/小孩等）及英文称呼词（MOM/DAD/BRO等），
# 仅提示避免模糊第三人称代词（他/她），正文优先直接用外号指代
BANNED_CN = ["他", "她"]
BANNED_EXCEPT = ["其他", "其它", "他们", "她们"]

BANNED_EN_WORDS = set()

RISK_WORDS = [
    "淹没", "埋住", "埋在", "窒息", "喘不过", "挣扎",
    "掐", "翻倒", "流血", "伤口", "昏迷", "晕倒"
]

BAD_FX = ["残影", "半透明分身", "重影", "拖尾人形", "分身"]

META_WORDS = [
    "保留原片", "原片形象", "参照原片", "参考原片", "按原视频",
    "按用户要求", "用户说", "备注：", "说明：", "注意：", "提示："
]

V41_TRIGGER_WORDS = [
    "分镜", "确认表", "镜位", "第一幕", "第二幕", "第三幕", "第四幕",
    "参数清单", "待审核方案"
]

CARTOON_2D_FACE_POISON = [
    "眼白撑满半张脸", "眼白瞬间撑满半张脸", "眼白占半张脸",
    "下巴掉到胸口", "方嘴骤然扯大", "方嘴扯大一倍", "眼珠当场弹飞"
]

CHIBI_BLINDBOX_POISON = [
    "脑袋大一号", "大头螺旋桨", "大头方块", "大头小孩"
]


def fail(msgs, tag, detail):
    msgs.append(("FAIL", tag, detail))


def warn(msgs, tag, detail):
    msgs.append(("WARN", tag, detail))


def check_common_safety(text, msgs):
    # 英文缩写与撇号
    if re.search(r"[A-Za-z]'[A-Za-z]", text):
        bad_apos = re.findall(r"[A-Za-z]+'[A-Za-z]+", text)
        fail(msgs, "缩写撇号", "出现英文缩写/撇号：%s" % ",".join(set(bad_apos)))

    # 冗余影视参数
    kelvin = re.findall(r"\b[2-7]\d{3}K\b", text)
    if kelvin:
        fail(msgs, "冗余参数", "出现色温参数 %s，禁止写色温" % ",".join(set(kelvin)))
    lens = re.findall(r"\b(?:1[468]|2[048]|35|50|85)mm\b", text)
    if lens:
        fail(msgs, "冗余参数", "出现焦段参数 %s，禁止写镜头焦段" % ",".join(set(lens)))
    cm_cnt = len(re.findall(r"厘米|cm\b", text, re.I))
    if cm_cnt >= 3:
        warn(msgs, "冗余参数", "出现 %d 处厘米尺寸，建议改为直观比例描述" % cm_cnt)

    # 中文禁词
    scan = text
    for exc in BANNED_EXCEPT:
        scan = scan.replace(exc, "")
    for w in BANNED_CN:
        if w in scan:
            p = scan.find(w)
            ctx = scan[max(0, p - 10):p + 12].replace("\n", " ")
            fail(msgs, "中文禁词", "出现「%s」：%s" % (w, ctx))

    for w in RISK_WORDS:
        if w in text:
            fail(msgs, "过审风控", "出现高风险词「%s」，请改为中性表达" % w)

    for w in BAD_FX:
        if w in text:
            fail(msgs, "禁手法", "出现旧手法词「%s」" % w)

    for w in META_WORDS:
        if w in text:
            fail(msgs, "说明词", "出现工作说明词「%s」" % w)


def check_v41_text(text, label=""):
    """v4.1 纯自然段直出规范校验（57b 实测不弹分镜确认表标准）"""
    msgs = []

    # 1. 首尾强制覆盖语（压制豆包“视频生成参数确认”默认流程）
    head = text[:200]
    tail = text[-200:]
    if "生成视频：现在立刻调用视频生成（Seedance 2.5）" not in head:
        fail(msgs, "首语强覆盖", "开头缺少「生成视频：现在立刻调用视频生成（Seedance 2.5）」强覆盖指令")
    if "不要列参数表" not in head or "不要输出分镜确认表" not in head:
        fail(msgs, "首语防确认", "开头缺少「不要列参数表 / 不要输出分镜确认表」防确认句")
    if "现在直接调用 Seedance 2.5，立即生成完整30秒视频" not in tail:
        fail(msgs, "尾语强覆盖", "结尾缺少「现在直接调用 Seedance 2.5，立即生成完整30秒视频」强覆盖指令")
    if "不要询问是否确认" not in tail:
        fail(msgs, "尾语防确认", "结尾缺少「不要询问是否确认」防确认句")

    # 2. 禁止分镜脚本信号（正文部分排除首尾强制语后检查，避免误杀显式禁止句）
    lines_all = text.strip().splitlines()
    body_only = "\n".join(lines_all[1:-1]) if len(lines_all) >= 3 else text
    if re.search(r"(?m)^##\s+", text):
        fail(msgs, "弹表风险", "出现 ## 二级标题")
    if re.search(r"【[^】]+】", text):
        fail(msgs, "弹表风险", "出现【标签】结构，v4.5 必须纯自然段撰写")
    if re.search(r"(?m)^\d+[–\-]?\d*｜\d+(?:\.\d+)?–", text):
        fail(msgs, "弹表风险", "出现编号时间码（1｜0.0–...｜），v4.5 必须纯自然段撰写")
    if re.search(r"角色[123]", text):
        fail(msgs, "弹表风险", "出现剧本代号「角色1/2/3」，请改用外观外号（如灰卷发方块人）")
    for w in V41_TRIGGER_WORDS:
        if w in body_only:
            fail(msgs, "弹表激活词", "正文出现易触发豆包分镜确认流程的词「%s」" % w)

    # 3. 黄金篇幅 1400–2400 字符（硬上限 3000）
    n_chars = len(text)
    if n_chars > 3000:
        fail(msgs, "篇幅", "全文 %d 字符，超过 v4.5 硬上限 3000" % n_chars)
    elif n_chars > 2400:
        warn(msgs, "篇幅", "全文 %d 字符，略高于推荐区间 1400–2400" % n_chars)
    elif n_chars < 1000:
        fail(msgs, "篇幅", "全文仅 %d 字符，信息量不足" % n_chars)

    # 4. v4.4 正宗 MC 官方预告片画风、Steve 标准模型、矩形像素五官与防 Q 版/2D 卡通形变
    if "我的世界" not in text or not re.search(r"16[×xX]16", text):
        fail(msgs, "画风", "缺少「我的世界」或「16×16」像素贴图描述")
    if not (("官方预告片" in text or "Official Trailer" in text) and ("Bare Bones" in text or "通透明亮" in text)):
        fail(msgs, "画风锚点", "缺少正宗光影锚点（需含「官方预告片/Official Trailer」及「Bare Bones/通透明亮」）")
    if "Steve" not in text and "史蒂夫" not in text:
        fail(msgs, "玩家模型", "缺少「Steve/史蒂夫」官方玩家模型比例锚点（易跑偏成 Q 版盲盒公仔）")
    if "90 度" not in text and "无倒角" not in text and "锐利" not in text:
        fail(msgs, "棱角硬锁", "缺少「90 度/无倒角/锐利」方块硬棱角描述（易产生圆角倒角）")
    if "矩形像素眼" not in text and "小巧像素眼" not in text:
        fail(msgs, "五官锁死", "缺少「矩形像素眼」硬锁描述（易跑偏成 2D 卡通大圆眼或豆豆眼）")
    for pw in CARTOON_2D_FACE_POISON:
        if pw in text:
            fail(msgs, "2D脸毒词", "出现会把 MC 脸拉崩成 2D 卡通大圆眼/大弧嘴的词「%s」，请改用肢体动作或头顶像素符号" % pw)
    for cw in CHIBI_BLINDBOX_POISON:
        if cw in text:
            fail(msgs, "盲盒毒词", "出现会把人物拉成圆角 Q 版豆豆眼盲盒公仔的词「%s」，小孩应写等比缩小 Steve 身材" % cw)
    excl_hits = sum(1 for k in ("积木", "黏土", "圆润", "像素滤镜", "圆弧曲面", "毛茸茸", "圆角倒角", "盲盒") if k in text)
    if excl_hits < 3:
        fail(msgs, "画风排偏", "需显式排除至少 3 项易跑偏材质（圆角倒角/盲盒/圆弧曲面/毛茸茸/积木/黏土/圆润/像素滤镜）")
    if "真实皮肤" not in text:
        fail(msgs, "压真人感", "缺少「真实皮肤」禁令")

    # 5. 规格与节奏节点（v5.4：多样运镜 + 禁比赞模板 + 自然定格结束）
    if "9:16" not in text or "30 秒" not in text:
        fail(msgs, "规格", "缺少「9:16」或「30 秒」声明")
    cam_moves = ("仰拍", "俯拍", "俯视", "环绕", "甩镜", "推近", "拉远", "拉升", "跟拍", "低角", "推进", "一镜到底", "横移")
    if not any(cm in text for cm in cam_moves):
        warn(msgs, "镜头调度", "建议自然写入 1–2 种差异化动态运镜（如低角仰拍、环绕甩背、高空俯拍拉升、甩镜对切、大幅拉远）")
    if "定格" not in text:
        fail(msgs, "收尾", "缺少「定格」收尾动作")
    black_scan = re.sub(r"(?:不要|不切|不用|不带|不加|严禁)[^，。；\n]*?(?:黑屏|黑幕)", "", text)
    if re.search(r"硬切黑屏|切黑屏|黑屏结束|黑幕|黑屏", black_scan):
        fail(msgs, "结尾禁黑屏", "v4.6 取消结尾黑屏/黑幕，请改为在明亮画面自然定格直接结束")
    thumbs_scan = re.sub(r"(?:严禁|禁止|不要|不许|绝不)[^，。；\n]*?(?:比赞|竖起?大?拇指|竖起长方块拇指)", "", text)
    if re.search(r"比赞|竖起?大?拇指|竖起长方块拇指", thumbs_scan):
        fail(msgs, "禁模板收尾", "v5.4 严禁使用「比赞/竖大拇指」模板动作，请改为剧情定制化差异收尾")
    if re.search(r"开场阳光(?:明媚|耀眼|灿烂)", text):
        warn(msgs, "慢起手提醒", "v5.0 建议改为「第0秒零铺垫瞬间切入爆发动作最高潮」，避免前0.5秒静态起手拉低停留率")

    # 6. 声音与三连拟声词
    sfx_hits = re.findall(r"“[^”]{1,6}”|配[一第].{1,8}[声响]", text)
    if len(sfx_hits) < 3:
        warn(msgs, "声音梗", "建议在故事里自然写入至少 3 处标志性音效拟声词（如“噔”“咔嚓”“叮”）")
    if "配音" not in text:
        fail(msgs, "配音", "缺少对白配音语调与语速说明")

    # 7. 台词与文末七色字幕清单对齐（兼容紧凑顿号连写与逐行竖排）
    sub_items = re.findall(r"(?:^|[：、\n])\s*([A-Z][A-Z0-9 ]*)（(红|橙|亮黄|荧光绿|青蓝|亮蓝|紫)）", text)
    sub_sentences = [s.strip() for s, _ in sub_items]
    sub_colors = [c for _, c in sub_items]
    total_words = sum(len(s.split()) for s in sub_sentences)

    if len(sub_sentences) == 0:
        fail(msgs, "字幕清单", "文末未解析到 `ENGLISH TEXT（颜色）` 字幕清单")
    else:
        if len(sub_sentences) < 4 or len(sub_sentences) > 16:
            fail(msgs, "句数", "字幕句数 %d 句，超出范围（推荐赛道A 6–12 句 / 赛道B 4–8 句，允许 4–16 句）" % len(sub_sentences))
        if total_words > 80:
            fail(msgs, "词数", "总词数 %d 词，超过 v5.5 上限 80 词" % total_words)

        first_sub_pos = text.find(sub_sentences[0] + "（")
        narrative_part = text[:first_sub_pos] if first_sub_pos > 0 else text

        for idx, (sent, col) in enumerate(zip(sub_sentences, sub_colors)):
            wc = len(sent.split())
            if wc > 12:
                fail(msgs, "单句过长", "第 %d 句「%s」共 %d 词（硬上限 12 词，建议 ≤10 词）" % (idx + 1, sent, wc))
            elif wc > 10:
                warn(msgs, "单句偏长", "第 %d 句「%s」共 %d 词（推荐 ≤10 词）" % (idx + 1, sent, wc))
            expect_c = COLORS[idx % 7]
            if col != expect_c:
                fail(msgs, "字幕配色", "第 %d 句「%s」用了 %s，应为 %s（首句红七色循环）" % (idx + 1, sent, col, expect_c))
            for w in sent.split():
                if w in BANNED_EN_WORDS:
                    fail(msgs, "禁用称呼", "台词出现禁用称呼词「%s」" % w)
            if sent not in narrative_part:
                fail(msgs, "台词对齐", "第 %d 句「%s」未出现在正文剧情叙述中" % (idx + 1, sent))

    check_common_safety(text, msgs)

    nf = sum(1 for m in msgs if m[0] == "FAIL")
    nw = sum(1 for m in msgs if m[0] == "WARN")
    print("模式：v5.5 MC 官方预告片 深度玩家共鸣+差异化镜头语言校验")
    if label:
        print("文件：%s" % label)
    print("字符数：%d（推荐 1400–2400，上限 3000）｜字幕：%d 句 / %d 词" % (
        n_chars, len(sub_sentences), total_words
    ))
    for lvl, tag, detail in msgs:
        print("[%s] %-10s %s" % (lvl, tag, detail))
    print("—" * 44)
    print("结果：%s（FAIL %d 项，WARN %d 项）" % ("通过" if nf == 0 else "未通过", nf, nw))
    return 0 if nf == 0 else 1


def extract_section(text, header):
    idx = text.find(header)
    if idx < 0:
        return ""
    start = idx + len(header)
    nxt = re.search(r"(?m)^【[^】]+】|^本条已是最终", text[start:])
    return text[start:start + nxt.start()].strip() if nxt else text[start:].strip()


def parse_v4_shots(timeline_text):
    pat = re.compile(
        r"(?m)^(\d+)(?:[–\-](\d+))?｜(\d+(?:\.\d+)?)–(\d+(?:\.\d+)?)｜(.+)$"
    )
    shots = []
    for m in pat.finditer(timeline_text):
        a = int(m.group(1))
        b = int(m.group(2)) if m.group(2) else None
        st = float(m.group(3))
        en = float(m.group(4))
        body = m.group(5).strip()
        shots.append({"a": a, "b": b, "start": st, "end": en, "body": body})
    return shots


def check_v4_text(text, label=""):
    """兼容旧版 v4.0 带【标签】投递版格式（提示已有弹表风险）"""
    msgs = []
    warn(msgs, "格式提醒", "当前为旧版 v4.0【标签】+编号时间码格式，豆包易弹分镜确认表；新稿请使用 v4.1 纯自然段直出格式")

    if "生成视频：现在立刻调用视频生成（Seedance 2.5）" not in text:
        fail(msgs, "防线1", "缺少开头强制调用语")
    if "不要输出分镜确认表" not in text[:300]:
        fail(msgs, "防线1", "开头缺少「不要输出分镜确认表」防线")
    if not re.search(r"【时间轴】[^\n]*不要整理成表格", text):
        fail(msgs, "防线2", "【时间轴】同行缺少「不要整理成表格」防线")
    if "直接调用 Seedance 2.5" not in text[-300:]:
        fail(msgs, "防线3", "结尾缺少强制调用 Seedance 2.5 尾语")
    if re.search(r"(?m)^##\s+", text):
        fail(msgs, "排版", "检测到 ## 二级标题")

    for tag in REQUIRED_TAGS:
        if tag not in text:
            fail(msgs, "模块", "缺少必选模块：%s" % tag)
    pos_hook = text.find("【一句话剧情】")
    if pos_hook < 0 or pos_hook > 400:
        fail(msgs, "置顶", "【一句话剧情】必须置顶（前 400 字符内）")

    n_chars = len(text)
    if n_chars > 6000:
        fail(msgs, "篇幅", "全文 %d 字符，超过 6000" % n_chars)
    elif n_chars < 2500:
        fail(msgs, "篇幅", "全文仅 %d 字符，低于 2500" % n_chars)

    style_sec = extract_section(text, "【画风】")
    anti_sec = extract_section(text, "【压真人感】")
    if "我的世界" not in style_sec or not re.search(r"16[×xX]16", style_sec):
        fail(msgs, "画风", "【画风】必须写明「我的世界」与「16×16」像素贴图")
    if "真实皮肤" not in anti_sec:
        fail(msgs, "压真人感", "【压真人感】缺少「真实皮肤」禁令")

    tl_sec = extract_section(text, "【时间轴】")
    shots = parse_v4_shots(tl_sec)
    if len(shots) < 18:
        fail(msgs, "时间轴", "只解析到 %d 个镜头行" % len(shots))

    sub_sec = extract_section(text, "【字幕】")
    sub_items = re.findall(r"([A-Z][A-Z0-9 ]*)（(红|橙|亮黄|荧光绿|青蓝|亮蓝|紫)）", sub_sec)
    sub_sentences = [s.strip() for s, _ in sub_items]
    total_words = sum(len(s.split()) for s in sub_sentences)
    if total_words > 30:
        fail(msgs, "词数", "总词数 %d 词，超过 30 词" % total_words)

    check_common_safety(text, msgs)

    nf = sum(1 for m in msgs if m[0] == "FAIL")
    nw = sum(1 for m in msgs if m[0] == "WARN")
    print("模式：v4.0 兼容校验")
    if label:
        print("文件：%s" % label)
    print("字符数：%d｜镜头段落：%d｜字幕：%d 句 / %d 词" % (
        n_chars, len(shots), len(sub_sentences), total_words
    ))
    for lvl, tag, detail in msgs:
        print("[%s] %-10s %s" % (lvl, tag, detail))
    print("—" * 44)
    print("结果：%s（FAIL %d 项，WARN %d 项）" % ("通过" if nf == 0 else "未通过", nf, nw))
    return 0 if nf == 0 else 1


def main():
    if len(sys.argv) < 2:
        print("用法: python scripts/check_v4.py <提示词文件> [--v40]")
        return 2
    path = sys.argv[1]
    text = io.open(path, encoding="utf-8-sig").read()
    if "--v40" in sys.argv or ("【一句话剧情】" in text and "--v41" not in sys.argv):
        return check_v4_text(text, label=path)
    return check_v41_text(text, label=path)


if __name__ == "__main__":
    sys.exit(main())
