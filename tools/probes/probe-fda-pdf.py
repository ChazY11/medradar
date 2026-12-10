"""测 FDA 技术文件 PDF 能不能真的取到，以及取到的是什么。

只读。这一步决定「官方技术文件获取成功率」——十六个问题里十个的答案都在这份 PDF 里。
"""

import hashlib
import urllib.error
import urllib.request

UA = "Mozilla/5.0 (compatible; MedRadar-device-intel/0.1)"

CASES = [
    ("510(k) K262205 (BodyGuardian, 2026-11-25)",
     "https://www.accessdata.fda.gov/cdrh_docs/pdf26/K262205.pdf"),
    ("510(k) K263827 (FARADRIVE+, 2026-11-23)",
     "https://www.accessdata.fda.gov/cdrh_docs/pdf26/K263827.pdf"),
    ("PMA P230035 (AGENT Drug-Coated Balloon)",
     "https://www.accessdata.fda.gov/cdrh_docs/pdf23/P230035B.pdf"),
    # 老的 K 号用的是不同的目录规则，一起测，看规则是否一致
    ("510(k) K213506（已知旧号，验目录规则）",
     "https://www.accessdata.fda.gov/cdrh_docs/pdf21/K213506.pdf"),
]

for label, url in CASES:
    print(f"  === {label} ===")
    print(f"      {url}")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            body = r.read()
            ctype = r.headers.get("Content-Type", "")
            clen = r.headers.get("Content-Length", "")
            print(f"      status={r.status}  {len(body):,} bytes  type={ctype}  declared={clen}")
            print(f"      sha256={hashlib.sha256(body).hexdigest()[:16]}…  head={body[:8]!r}")
            if body[:4] == b"%PDF":
                # 数一下页数标记，粗略判断是不是完整文档
                pages = body.count(b"/Type /Page") or body.count(b"/Type/Page")
                print(f"      PDF：约 {pages} 个页面对象")
            else:
                print(f"      不是 PDF —— 前 200 字节: {body[:200]!r}")
    except urllib.error.HTTPError as e:
        print(f"      HTTPError {e.code}: {e.reason}")
    except Exception as e:  # noqa: BLE001
        print(f"      {type(e).__name__}: {str(e)[:160]}")
    print()
