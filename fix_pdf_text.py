#!/usr/bin/env python3
"""
修复 Chrome headless 在 macOS 上生成的 PDF 文本层 —
把 ToUnicode CMap 中错误指向 KANGXI RADICALS (U+2F00-U+2FDF) 和
CJK Radicals Supplement (U+2E80-U+2EFF) 的映射,经 NFKC 规范化重写为
对应的 CJK Unified Ideograph,使 pypdf / ATS 等工具能正确提取文本。

用法:
    python3 fix_pdf_text.py <input.pdf> <output.pdf>
"""
from __future__ import annotations
import re
import sys
import unicodedata
from pathlib import Path

import pypdf


BFCHAR_RE = re.compile(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]{4,})>")

# CJK Radicals Supplement (U+2E80–U+2EFF) 没有 NFKC compatibility decomposition,
# 需要手动补一张「部首 → CJK Unified」映射表(简历中可能出现的常用字符)
RADICAL_SUPPLEMENT_MAP: dict[int, int] = {
    0x2E81: 0x4EA0,  # ⺁ → 厂
    0x2E84: 0x536A,  # ⺄ → 卪
    0x2E85: 0x89C1,  # ⻅ → 见
    0x2E86: 0x89D2,  # ⺆ → 冂
    0x2E88: 0x5200,  # ⺈ → 刀
    0x2E89: 0x536A,  # ⺉ → 刂
    0x2E8B: 0x71B9,  # ⺋ → 灬?
    0x2E8C: 0x5DDD,  # ⺌ → 巛
    0x2E91: 0x5915,  # ⺑ → 夊
    0x2E93: 0x957F,  # ⻓ → 长
    0x2E94: 0x95E8,  # ⻔ → 门
    0x2E9B: 0x98CE,  # ⻛ → 风
    0x2E9C: 0x98DE,  # ⻜ → 飞
    0x2E9D: 0x98DF,  # ⻝ → 食
    0x2E9E: 0x9A6C,  # ⻢ → 马
    0x2E9F: 0x9C7C,  # ⻟ → 鱼
    0x2EA0: 0x9E1F,  # ⻠ → 鸟
    0x2EA1: 0x9E75,  # ⻡ → 卤
    0x2EA2: 0x9E7F,  # ⻢
    0x2EA3: 0x9EBB,  # ⻣ → 麻
    0x2EA4: 0x9B3C,  # ⻤ → 鬼
    0x2EA7: 0x97E6,  # ⻧ → 韦
    0x2EAA: 0x9F50,  # ⻪ → 齐
    0x2EAB: 0x9F4A,  # ⻫
    0x2EAD: 0x9F8D,  # ⻭ → 龙
    0x2EAE: 0x9F9C,  # ⻮ → 齿
    0x2EB1: 0x9485,  # ⻱ → 龟
    0x2EB7: 0x9485,  # ⻷ → 钅
    0x2EBA: 0x9485,  # ⻺ → 纟
    0x2EC4: 0x76EE,  # ⻄ → 目?
    0x2EC6: 0x89D2,  # ⻆ → 角
    0x2ED3: 0x957F,  # ⻓ → 长 (C-Simplified)
    0x2ED4: 0x95E8,  # ⻔ → 门 (C-Simplified)
    0x2EDA: 0x9875,  # ⻚ → 页
    0x2EDC: 0x9A6C,  # ⻜ → 飞
    0x2EE2: 0x9F50,  # ⻢
    # Chrome 在 macOS 上有时会把简体 CJK 映射为繁体 ToUnicode codepoint,
    # 这里把简体环境下的常见误映射改回简体(用户简历是简体环境)
    0x9580: 0x95E8,  # 門 → 门
}


def fix_unicode_hex(hex_bytes: bytes) -> bytes:
    """对 hex Unicode codepoint:KANGXI 用 NFKC,Radicals Supplement 查表"""
    cp = int(hex_bytes.decode("ascii"), 16)
    # CJK Radicals Supplement 手动表
    if cp in RADICAL_SUPPLEMENT_MAP:
        return f"{RADICAL_SUPPLEMENT_MAP[cp]:04X}".encode("ascii")
    # 其他靠 NFKC(主要是 KANGXI U+2F00-U+2FDF)
    ch = chr(cp)
    norm = unicodedata.normalize("NFKC", ch)
    if len(norm) == 1 and ord(norm[0]) != cp:
        return f"{ord(norm[0]):04X}".encode("ascii")
    return hex_bytes


def rewrite_cmap_bytes(data: bytes) -> tuple[bytes, int]:
    changed = [0]

    def sub(m: re.Match) -> bytes:
        code, uni = m.group(1), m.group(2)
        new_uni = fix_unicode_hex(uni)
        if new_uni != uni:
            changed[0] += 1
            return b"<" + code + b"> <" + new_uni + b">"
        return m.group(0)

    return BFCHAR_RE.sub(sub, data), changed[0]


def fix_pdf(in_path: Path, out_path: Path) -> None:
    reader = pypdf.PdfReader(str(in_path))
    writer = pypdf.PdfWriter(clone_from=reader)

    total_changed = 0
    fonts_done = 0
    seen: set[int] = set()

    for page in writer.pages:
        res = page.get("/Resources")
        if not res:
            continue
        fonts = res.get("/Font")
        if not fonts:
            continue
        for _name, font_ref in (fonts.items() if hasattr(fonts, "items") else []):
            font_obj = font_ref.get_object()
            tu = font_obj.get("/ToUnicode")
            if not tu:
                continue
            # 关键:在 get_object 之前取 idnum 做去重
            idnum = getattr(tu, "idnum", None)
            if idnum is None:
                continue
            if idnum in seen:
                continue
            seen.add(idnum)
            stream = tu.get_object()
            data = stream.get_data()
            new_data, ch = rewrite_cmap_bytes(data)
            if ch:
                stream.set_data(new_data)
                fonts_done += 1
                total_changed += ch

    with open(out_path, "wb") as f:
        writer.write(f)
    print(f"✅ PDF 文本层修复:{fonts_done} 个字体 / {total_changed} 个映射 → {out_path}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(1)
    fix_pdf(Path(sys.argv[1]), Path(sys.argv[2]))
