#!/usr/bin/env python3
"""定位专利卡的取值来源：patent_note 在各处怎么赋值、card 用的是哪一个。"""
from pathlib import Path

text = Path("medradar/radar/pages.py").read_text(encoding="utf-8").replace("\r\n", "\n")
lines = text.split("\n")


def enclosing_function(line_index: int) -> str:
    for j in range(line_index - 1, -1, -1):
        if lines[j].startswith("def "):
            return lines[j][:52]
    return "?"


for number, line in enumerate(lines, 1):
    if "patent_note" in line or ("card(" in line and "专利" in line):
        print(f"  L{number:<6} {line.strip()[:70]:<72} ← {enclosing_function(number)}")
