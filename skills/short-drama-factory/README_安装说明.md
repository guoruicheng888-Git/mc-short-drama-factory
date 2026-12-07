# 30 秒短剧工厂（v4.5）· 使用与自检说明

一句话：把 30 秒竖屏短剧需求，写成可直接粘进**豆包快速思考模式、以强覆盖指令压制参数确认并一次直出正宗《我的世界》官方预告片画风 Seedance 2.5** 的爆款提示词（1400–2400 字符纯自然段）。

## 一、目录结构

```text
.agents/skills/short-drama-factory/
├─ SKILL.md              ← v4.1 技能入口（DeepSeek 与本工具共用）
├─ key.txt               ← Gemini API Key（一行无引号，用于自动读片）
├─ references/
│  ├─ v4-rules.md        ← v4.1 纯自然段直出硬规则
│  ├─ skeleton.md        ← v4.1 九段纯自然段黄金骨架
│  ├─ example.md         ← v4.1 实测标杆样例（57b）
│  ├─ incidents.md       ← 真实翻车台账
│  ├─ read-template.md   ← 无 Key 网页版 Gemini 读片模板
│  └─ rules.md           ← 历史详尽参考与特殊档查阅手册
├─ scripts/
│  ├─ gemini_video.py    ← 自动读 YouTube 视频脚本
│  ├─ check_v4.py        ← v4.1（兼 v4.0）自动硬闸门校验脚本
│  ├─ check_prompt.py    ← 统一校验入口（新稿默认走 v4.1，自动兼容老版）
│  └─ check_logic.py     ← 提示词库逻辑体检脚本
└─ archive_v3/           ← 升级前 v3 完整备份
```

## 二、手动跑自检脚本

```bash
python scripts/check_prompt.py "C:\Users\Administrator\Desktop\短剧提示词库\你的提示词.txt"
```
输出 `结果：通过（FAIL 0 项）` 即达标。
