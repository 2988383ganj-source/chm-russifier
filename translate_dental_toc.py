#!/usr/bin/env python3
import re, time, requests
from pathlib import Path

src = Path(r"C:\dental_orig_toc\_Temp.hhc")   # оригинальный английский
dst = Path(r"C:\dental_ru\_Temp.hhc")          # куда пишем переведённый

def gt(text):
    for _ in range(4):
        try:
            r = requests.get("https://translate.googleapis.com/translate_a/single",
                params={"client":"gtx","sl":"en","tl":"ru","dt":"t","q":text},
                headers={"User-Agent":"Mozilla/5.0"}, timeout=20)
            if r.status_code == 200:
                return "".join(s[0] for s in r.json()[0] if s[0])
            if r.status_code == 429: time.sleep(20)
        except: time.sleep(5)
    return text

content = src.read_text(encoding="ascii", errors="replace")
# Обновляем пути
content = content.replace("WorkNC%20Dental%20EN/","WorkNC_Dental_EN/")
content = content.replace("%20"," ")

# Переводим Name значения
names = list(dict.fromkeys(re.findall(r'<param name="Name" value="([^"]+)"', content)))
skip = {"SiteType","Window Styles","ExWindow Styles","FrameName","ImageType","ImageNumber"}
to_tr = [n for n in names if n not in skip and not n.startswith("http")]
print(f"Переводим {len(to_tr)} строк...")
tr = {}
SEP = "\n[|]\n"
BATCH = 25
for i in range(0, len(to_tr), BATCH):
    batch = to_tr[i:i+BATCH]
    combined = SEP.join(batch)
    result = gt(combined)
    parts = result.split("[|]")
    if len(parts) == len(batch):
        for orig, trans in zip(batch, parts): tr[orig] = trans.strip()
    else:
        for orig in batch: tr[orig] = gt(orig); time.sleep(0.2)
    time.sleep(0.3)
    print(f"  {i+len(batch)}/{len(to_tr)}")

def replace_name(m):
    v = m.group(1)
    return f'<param name="Name" value="{tr.get(v,v)}"'

result = re.sub(r'<param name="Name" value="([^"]+)"', replace_name, content)
dst.write_text(result, encoding="utf-8")
print(f"Готово! Переведено {len(tr)} строк -> {dst}")
