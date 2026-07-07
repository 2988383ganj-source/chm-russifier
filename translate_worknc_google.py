#!/usr/bin/env python3
"""WORKNC Help Translator — Google Translate (бесплатно, 4 потока)"""

import json
import re
import sys
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import requests

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

WORKNC_DIR    = Path(r"C:\Users\Андрей\Downloads\ang\worknc_russian")
PROGRESS_FILE = Path(r"C:\Users\Андрей\Downloads\ang\worknc_progress.json")
PAUSE         = 0.3    # сек между батч-запросами внутри одного потока
BATCH_SIZE    = 20     # текстов за один запрос
SEP           = "\n⟦⟧\n"
WORKERS       = 4      # параллельных потока


# ─── Google Translate ────────────────────────────────────────────────────────

_session_local = threading.local()

def get_session() -> requests.Session:
    if not hasattr(_session_local, "s"):
        _session_local.s = requests.Session()
        _session_local.s.headers.update({"User-Agent": "Mozilla/5.0"})
    return _session_local.s


def gt_translate(text: str, retries: int = 4) -> str:
    s = get_session()
    for attempt in range(retries):
        try:
            r = s.get(
                "https://translate.googleapis.com/translate_a/single",
                params={"client": "gtx", "sl": "en", "tl": "ru", "dt": "t", "q": text},
                timeout=20,
            )
            if r.status_code == 200:
                data = r.json()
                return "".join(seg[0] for seg in data[0] if seg[0])
            if r.status_code == 429:
                wait = 20 * (attempt + 1)
                time.sleep(wait)
        except Exception:
            time.sleep(5 * (attempt + 1))
    return text


def gt_batch(texts: list[str]) -> list[str]:
    combined = SEP.join(texts)
    result   = gt_translate(combined)
    parts    = result.split("⟦⟧")
    if len(parts) == len(texts):
        return [p.strip() for p in parts]
    out = []
    for t in texts:
        out.append(gt_translate(t))
        time.sleep(0.2)
    return out


# ─── HTML обработка ──────────────────────────────────────────────────────────

SKIP_TAGS = {"script", "style", "head"}


def is_already_russian(text: str) -> bool:
    cyr = len(re.findall(r"[Ѐ-ӿ]", text))
    lat = len(re.findall(r"[a-zA-Z]", text))
    return (cyr + lat) > 200 and cyr / (cyr + lat) > 0.40


def translate_html(html: str) -> str:
    html = re.sub(r"Windows-1252", "UTF-8", html, flags=re.IGNORECASE)
    tokens = re.split(r"(<[^>]+>|<!--.*?-->)", html, flags=re.DOTALL)

    skip_depth = 0
    to_translate: list[tuple[int, str]] = []

    for i, tok in enumerate(tokens):
        if tok.startswith("<!--") or tok.startswith("<?"):
            continue
        if tok.startswith("<"):
            m = re.match(r"<(/?)(\w+)", tok)
            if m:
                closing = m.group(1) == "/"
                tag     = m.group(2).lower()
                if tag in SKIP_TAGS:
                    skip_depth += -1 if closing else 1
                    skip_depth  = max(skip_depth, 0)
        elif skip_depth == 0:
            stripped = tok.strip()
            if stripped and len(stripped) > 2:
                to_translate.append((i, stripped))

    if not to_translate:
        return html

    indices = [idx for idx, _ in to_translate]
    texts   = [txt for _, txt in to_translate]
    translated: list[str] = []

    for i in range(0, len(texts), BATCH_SIZE):
        batch  = texts[i : i + BATCH_SIZE]
        result = gt_batch(batch)
        translated.extend(result)
        if i + BATCH_SIZE < len(texts):
            time.sleep(PAUSE)

    for idx, orig, trans in zip(indices, texts, translated):
        tokens[idx] = tokens[idx].replace(orig, trans, 1)

    result_html = "".join(tokens)

    title_m = re.search(r"<title>([^<]+)</title>", result_html, re.IGNORECASE)
    if title_m:
        title_ru = gt_translate(title_m.group(1).strip())
        result_html = (
            result_html[: title_m.start(1)]
            + title_ru
            + result_html[title_m.end(1):]
        )

    return result_html


def read_file(path: Path) -> str:
    for enc in ("windows-1252", "utf-8", "latin-1"):
        try:
            return path.read_text(encoding=enc)
        except UnicodeDecodeError:
            continue
    return path.read_bytes().decode("utf-8", errors="replace")


# ─── Прогресс (потокобезопасно) ──────────────────────────────────────────────

_lock    = threading.Lock()
_done    = set()
_errors  = 0
_counter = 0


def load_progress() -> set:
    if PROGRESS_FILE.exists():
        return set(json.loads(PROGRESS_FILE.read_text(encoding="utf-8")))
    return set()


def save_progress():
    with _lock:
        PROGRESS_FILE.write_text(
            json.dumps(sorted(_done), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


# ─── Обработка одного файла ──────────────────────────────────────────────────

def process_file(filepath: Path) -> bool:
    global _errors, _counter
    try:
        content = read_file(filepath)
        if len(content.strip()) < 150 or is_already_russian(content):
            fixed = re.sub(r"Windows-1252", "UTF-8", content, flags=re.IGNORECASE)
            filepath.write_text(fixed, encoding="utf-8")
        else:
            translated = translate_html(content)
            filepath.write_text(translated, encoding="utf-8")

        with _lock:
            _done.add(str(filepath))
            _counter += 1
        return True

    except Exception as e:
        with _lock:
            _errors += 1
        print(f"  ОШИБКА {filepath.name}: {e}", flush=True)
        return False


# ─── Главный цикл ────────────────────────────────────────────────────────────

def main():
    global _done

    print("=" * 60, flush=True)
    print(f"  WORKNC Translator — Google Translate x{WORKERS} потоков", flush=True)
    print("=" * 60, flush=True)

    files = sorted(
        f for ext in ("*.htm", "*.html") for f in WORKNC_DIR.rglob(ext)
    )
    _done     = load_progress()
    remaining = [f for f in files if str(f) not in _done]

    print(f"\n  Всего   : {len(files)}", flush=True)
    print(f"  Готово  : {len(_done)}", flush=True)
    print(f"  Осталось: {len(remaining)}", flush=True)
    print(f"  Потоков : {WORKERS}\n", flush=True)

    if not remaining:
        print("  Все файлы переведены!", flush=True)
        return

    start      = time.time()
    total      = len(remaining)
    report_every = 20

    with ThreadPoolExecutor(max_workers=WORKERS) as executor:
        futures = {executor.submit(process_file, f): f for f in remaining}
        completed = 0
        for future in as_completed(futures):
            completed += 1
            if completed % report_every == 0:
                elapsed = time.time() - start
                rate    = completed / elapsed
                eta     = (total - completed) / rate
                with _lock:
                    done_cnt = len(_done)
                    err_cnt  = _errors
                print(
                    f"  [{done_cnt:4d}/{len(files)}] "
                    f"{completed * 100 // total:3d}%  "
                    f"ETA ~{int(eta // 3600)}ч{int((eta % 3600) // 60):02d}м  "
                    f"ошибок: {err_cnt}",
                    flush=True,
                )
                save_progress()

    save_progress()
    elapsed = time.time() - start
    print("\n" + "=" * 60, flush=True)
    print(f"  Готово: {len(_done)}/{len(files)} за {elapsed / 60:.0f} мин", flush=True)
    print("=" * 60, flush=True)


if __name__ == "__main__":
    main()
