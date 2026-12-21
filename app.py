import os
import re
import json
import hashlib
import urllib.parse
import urllib.request
from flask import Flask, request, redirect, render_template_string, make_response, jsonify
from werkzeug.utils import secure_filename

try:
    from gtts import gTTS
except Exception:
    gTTS = None

try:
    from PIL import Image
except Exception:
    Image = None

from model import (
    load_data,
    save_data,
    load_state,
    save_state,
    create_new_word,
    get_current_word,
    get_word_by_id,
    update_after_review,
    get_stats,
    get_topic_list,
    get_words_in_topic,
    get_memory_metrics,
    compute_review_schedule,
    get_leaderboard,
    is_topic_completed,
    reset_topic,
)

app = Flask(__name__)

DATA_DIR = os.environ.get("DATA_DIR", ".")
os.makedirs(DATA_DIR, exist_ok=True)

DATA_FILE_PATH = os.path.join(DATA_DIR, "words_travel.json")
UPLOAD_DIR = os.path.join("static", "uploads")
AUDIO_CACHE_DIR = os.path.join("static", "audio_cache")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(AUDIO_CACHE_DIR, exist_ok=True)

DEFAULT_BG_IMAGE = "/static/bg_default.jpg"
ALLOWED_IMAGE_EXTS = {"png", "jpg", "jpeg", "webp"}

DEFAULT_SAMPLE_WORDS = [
    {
        "id": 1,
        "word": "boarding pass",
        "meaning": "thẻ lên máy bay",
        "topic": "Travel",
        "example": "Please have your boarding pass ready at the security check.",
        "example_vi": "Vui lòng chuẩn bị sẵn thẻ lên máy bay ở cổng kiểm tra an ninh.",
        "ipa": "/ˈbɔː.dɪŋ pɑːs/",
        "pos": "noun",
        "level": "A2",
        "mastered": False,
        "reps": 0,
        "lapses": 0,
        "stability": 1.0,
        "difficulty": 1.0,
        "last_reviewed": None,
    },
    {
        "id": 2,
        "word": "itinerary",
        "meaning": "lịch trình chuyến đi",
        "topic": "Travel",
        "example": "We finalized our itinerary for the four-day coastal trip.",
        "example_vi": "Chúng tôi đã chốt lịch trình cho chuyến đi biển bốn ngày.",
        "ipa": "/aɪˈtɪn.ər.ər.i/",
        "pos": "noun",
        "level": "B1",
        "mastered": False,
        "reps": 0,
        "lapses": 0,
        "stability": 1.0,
        "difficulty": 1.0,
        "last_reviewed": None,
    },
    {
        "id": 3,
        "word": "accommodation",
        "meaning": "chỗ ở / lưu trú",
        "topic": "Travel",
        "example": "Accommodation near the beach sells out quickly in summer.",
        "example_vi": "Chỗ ở gần bãi biển hết phòng rất nhanh vào mùa hè.",
        "ipa": "/əˌkɒm.əˈdeɪ.ʃən/",
        "pos": "noun",
        "level": "B1",
        "mastered": False,
        "reps": 0,
        "lapses": 0,
        "stability": 1.0,
        "difficulty": 1.0,
        "last_reviewed": None,
    },
    {
        "id": 4,
        "word": "currency exchange",
        "meaning": "đổi tiền tệ",
        "topic": "Travel",
        "example": "You can find a currency exchange counter at the arrivals hall.",
        "example_vi": "Bạn có thể tìm quầy đổi tiền tệ ở sảnh đến.",
        "ipa": "/ˈkʌr.ən.si ɪksˈtʃeɪndʒ/",
        "pos": "noun phrase",
        "level": "A2",
        "mastered": False,
        "reps": 0,
        "lapses": 0,
        "stability": 1.0,
        "difficulty": 1.0,
        "last_reviewed": None,
    },
]


def _get_user_state_path(user_id: str) -> str:
    clean_id = "".join(c for c in (user_id or "") if c.isalnum())
    if not clean_id:
        clean_id = "default"
    return os.path.join(DATA_DIR, f"state_{clean_id}.json")


def _read_user_state(user_id: str) -> dict:
    path = _get_user_state_path(user_id)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    merged = load_state()
                    merged.update(data)
                    return merged
        except Exception as err:
            print("Error reading user state:", err)
    return load_state()


def _write_user_state(user_id: str, state: dict) -> None:
    path = _get_user_state_path(user_id)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
    except Exception as err:
        print("Error writing user state:", err)


def _delete_old_bg_file(current_bg: str) -> None:
    if not current_bg or current_bg == DEFAULT_BG_IMAGE:
        return
    prefix = "/static/uploads/"
    if current_bg.startswith(prefix):
        filename = secure_filename(current_bg[len(prefix):])
        if filename:
            full_path = os.path.join(UPLOAD_DIR, filename)
            if os.path.isfile(full_path):
                try:
                    os.remove(full_path)
                except Exception as err:
                    print("Error removing old background image:", err)


def _is_valid_image_file(file_storage) -> bool:
    if not file_storage or not file_storage.filename:
        return False
    filename = secure_filename(file_storage.filename)
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        return False

    if Image is not None:
        try:
            pos = file_storage.stream.tell()
            file_storage.stream.seek(0)
            with Image.open(file_storage.stream) as img:
                img.verify()
            file_storage.stream.seek(pos)
            return True
        except Exception:
            try:
                file_storage.stream.seek(0)
            except Exception:
                pass
            return False
    return True


def _clean_word_str(text: str) -> str:
    s = (text or "").strip()
    s = re.sub(r"\s*\([^)]*\)\s*", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _clean_meaning_str(text: str) -> str:
    s = (text or "").strip()
    s = re.sub(r"\s*\([^)]*\)\s*", " ", s)
    s = re.sub(r"\s*/\s*", " / ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _clean_example_str(text: str) -> str:
    s = (text or "").strip()
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _normalize_word_list(word_list: list) -> list:
    if not isinstance(word_list, list):
        return []
    result = []
    for idx, entry in enumerate(word_list, start=1):
        if not isinstance(entry, dict):
            continue
        item = dict(entry)
        if "id" not in item or item["id"] is None:
            item["id"] = idx

        # Support both English and Vietnamese JSON keys seamlessly
        raw_word = item.get("word") or item.get("tu") or item.get("en") or item.get("term") or ""
        raw_meaning = item.get("meaning") or item.get("nghia") or item.get("vi") or ""
        raw_topic = item.get("topic") or item.get("chu_de") or "General"
        raw_example = item.get("example") if "example" in item else item.get("vi_du")
        raw_example_vi = item.get("example_vi") if "example_vi" in item else item.get("dich_vi_du")
        raw_ipa = item.get("ipa") or item.get("phien_am") or ""
        raw_level = item.get("level") or item.get("do_kho") or ""

        item["word"] = _clean_word_str(raw_word)
        item["meaning"] = _clean_meaning_str(raw_meaning)
        item["topic"] = (raw_topic or "General").strip() or "General"
        if raw_ipa and not item.get("ipa"):
            item["ipa"] = str(raw_ipa).strip()
        if raw_level and not item.get("level"):
            item["level"] = str(raw_level).strip()
        if raw_example is not None:
            item["example"] = _clean_example_str(raw_example)
        if raw_example_vi is not None:
            item["example_vi"] = _clean_meaning_str(raw_example_vi)
        result.append(item)
    return result


def _load_and_normalize_data() -> list:
    file_exists = os.path.exists(DATA_FILE_PATH)
    word_list = load_data(DATA_FILE_PATH)
    if not file_exists and not word_list:
        sample = [dict(w) for w in DEFAULT_SAMPLE_WORDS]
        save_data(DATA_FILE_PATH, sample)
        return _normalize_word_list(sample)
    return _normalize_word_list(word_list)


def _normalize_state(state: dict, word_list: list) -> dict:
    if not isinstance(state, dict):
        state = load_state()

    topics = get_topic_list(word_list)
    current_topic = state.get("selected_topic", "ALL")

    if current_topic != "ALL" and current_topic not in topics:
        state["selected_topic"] = "ALL"

    current_word = get_current_word(word_list, state)
    if current_word is not None:
        state["current_word_id"] = current_word.get("id")
    else:
        state["current_word_id"] = None

    return state


def _get_or_create_mp3(text: str, lang: str = "en") -> str | None:
    clean_text = (text or "").strip()
    if not clean_text:
        return None
    clean_text = clean_text[:200]
    lang = "vi" if lang == "vi" else "en"

    key = hashlib.md5(f"{lang}:{clean_text}".encode("utf-8")).hexdigest()
    filename = f"{key}.mp3"
    filepath = os.path.join(AUDIO_CACHE_DIR, filename)

    if os.path.exists(filepath) and os.path.getsize(filepath) > 0:
        return f"/static/audio_cache/{filename}"

    if gTTS is not None:
        try:
            tts = gTTS(text=clean_text, lang=lang)
            tts.save(filepath)
            if os.path.exists(filepath) and os.path.getsize(filepath) > 0:
                return f"/static/audio_cache/{filename}"
        except Exception as err:
            print("gTTS error:", err)

    try:
        q = urllib.parse.quote(clean_text)
        url = f"https://translate.google.com/translate_tts?ie=UTF-8&q={q}&tl={lang}&client=tw-ob"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            },
        )
        with urllib.request.urlopen(req, timeout=6) as resp:
            audio_bytes = resp.read()
            if audio_bytes and len(audio_bytes) > 100:
                with open(filepath, "wb") as f:
                    f.write(audio_bytes)
                return f"/static/audio_cache/{filename}"
    except Exception as err:
        print("MP3 fallback download error:", err)

    return None


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<meta name="theme-color" content="#3B2314">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="Vocab Study">
<link rel="manifest" href="/manifest.json">
<title>Topic-Based Vocabulary Study</title>
<style>
  :root {
    --bg-overlay: rgba(247, 241, 232, 0.72);
    --card-bg: rgba(255, 253, 249, 0.90);
    --card-soft: rgba(253, 248, 240, 0.86);
    --ink: #2C1A11;
    --muted: #6B5344;
    --brown: #5C3A21;
    --brown-dark: #3B2314;
    --brown-light: #EFE3D2;
    --gold: #C88A2B;
    --gold-soft: #F8E8C8;
    --green: #2E6F40;
    --green-bg: #E3F3E8;
    --red: #A63A2B;
    --red-bg: #FBE6E3;
    --border: rgba(92, 58, 33, 0.16);
    --shadow: 0 10px 28px rgba(44, 26, 17, 0.12);
    --radius: 20px;
  }

  * {
    box-sizing: border-box;
    -webkit-tap-highlight-color: transparent;
  }

  body {
    margin: 0;
    min-height: 100vh;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    color: var(--ink);
    background-color: #2C1A11;
    background-image:
      linear-gradient(var(--bg-overlay), var(--bg-overlay)),
      url("{{ bg_image }}");
    background-size: cover;
    background-position: center;
    background-attachment: fixed;
    padding: 14px 14px 40px;
  }

  .app-wrap {
    max-width: 780px;
    margin: 0 auto;
  }

  .topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    background: var(--card-bg);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 12px 16px;
    box-shadow: var(--shadow);
    margin-bottom: 12px;
    flex-wrap: wrap;
  }

  .brand-title {
    font-size: 18px;
    font-weight: 800;
    color: var(--brown-dark);
    margin: 0;
    letter-spacing: -0.2px;
  }

  .brand-sub {
    font-size: 12px;
    color: var(--muted);
    margin-top: 2px;
  }

  .top-actions {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }

  .btn {
    border: 1px solid var(--border);
    background: #FFFDF9;
    color: var(--ink);
    border-radius: 12px;
    padding: 8px 12px;
    font-size: 13px;
    font-weight: 700;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    text-decoration: none;
    transition: transform 0.12s ease, background 0.15s ease;
  }

  .btn:active {
    transform: scale(0.97);
  }

  .btn-primary {
    background: var(--brown);
    color: #FFF;
    border-color: var(--brown);
  }

  .btn-gold {
    background: var(--gold);
    color: #FFF;
    border-color: var(--gold);
  }

  .btn-soft {
    background: var(--brown-light);
    color: var(--brown-dark);
  }

  .btn-danger {
    background: var(--red-bg);
    color: var(--red);
    border-color: rgba(166, 58, 43, 0.25);
  }

  .stats-bar {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
    margin-bottom: 12px;
  }

  .stat-box {
    background: var(--card-bg);
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 10px 12px;
    text-align: center;
    box-shadow: var(--shadow);
  }

  .stat-num {
    font-size: 18px;
    font-weight: 800;
    color: var(--brown-dark);
  }

  .stat-label {
    font-size: 11px;
    color: var(--muted);
    margin-top: 2px;
  }

  .card {
    background: var(--card-bg);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    border: 1px solid var(--border);
    border-radius: 24px;
    padding: 18px;
    box-shadow: var(--shadow);
    margin-bottom: 12px;
  }

  .topic-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
    margin-bottom: 12px;
  }

  select, input[type="text"], textarea {
    width: 100%;
    border: 1px solid rgba(92, 58, 33, 0.24);
    background: rgba(255, 255, 255, 0.92);
    color: var(--ink);
    border-radius: 12px;
    padding: 10px 12px;
    font-size: 14px;
    font-family: inherit;
  }

  select {
    width: auto;
    min-width: 190px;
    padding: 8px 12px;
    font-weight: 700;
  }

  .word-stage {
    background: var(--card-soft);
    border: 1px solid var(--border);
    border-radius: 20px;
    padding: 20px 16px;
    text-align: center;
  }

  .badge-row {
    display: flex;
    justify-content: center;
    gap: 8px;
    flex-wrap: wrap;
    margin-bottom: 10px;
  }

  .badge {
    font-size: 11px;
    font-weight: 700;
    padding: 4px 10px;
    border-radius: 999px;
    background: var(--brown-light);
    color: var(--brown-dark);
  }

  .badge-gold {
    background: var(--gold-soft);
    color: #7A4E0B;
  }

  .badge-green {
    background: var(--green-bg);
    color: var(--green);
  }

  .word-main {
    font-size: 32px;
    font-weight: 800;
    color: var(--brown-dark);
    margin: 6px 0 4px;
    word-break: break-word;
  }

  .ipa-text {
    font-size: 15px;
    color: var(--muted);
    margin-bottom: 12px;
  }

  .audio-row {
    display: flex;
    justify-content: center;
    gap: 8px;
    flex-wrap: wrap;
    margin-bottom: 14px;
  }

  .meaning-box {
    background: #FFFDF9;
    border: 1px dashed rgba(92, 58, 33, 0.28);
    border-radius: 16px;
    padding: 14px;
    margin-top: 10px;
    text-align: left;
    display: none;
  }

  .meaning-box.show {
    display: block;
  }

  .meaning-vi {
    font-size: 15px;
    color: var(--ink);
    margin-bottom: 8px;
  }

  .example-box {
    font-size: 13px;
    color: var(--muted);
    background: var(--brown-light);
    padding: 10px 12px;
    border-radius: 12px;
  }

  .action-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
    margin-top: 14px;
  }

  .btn-big {
    padding: 13px 14px;
    font-size: 15px;
    border-radius: 14px;
    justify-content: center;
  }

  .panel {
    display: none;
    margin-top: 12px;
    background: var(--card-soft);
    border: 1px solid var(--border);
    border-radius: 18px;
    padding: 14px;
  }

  .panel.show {
    display: block;
  }

  .form-group {
    margin-bottom: 10px;
  }

  .form-label {
    display: block;
    font-size: 12px;
    font-weight: 700;
    color: var(--brown-dark);
    margin-bottom: 4px;
  }

  .quiz-option {
    width: 100%;
    text-align: left;
    padding: 12px 14px;
    border-radius: 12px;
    border: 1px solid var(--border);
    background: #FFF;
    font-size: 14px;
    font-weight: 600;
    margin-bottom: 8px;
    cursor: pointer;
  }

  .quiz-option.correct {
    background: var(--green-bg);
    border-color: var(--green);
    color: var(--green);
  }

  .quiz-option.wrong {
    background: var(--red-bg);
    border-color: var(--red);
    color: var(--red);
  }

  .compact-exit-bar {
    display: none;
    justify-content: flex-end;
    margin-bottom: 8px;
  }

  .compact-mode .compact-exit-bar {
    display: flex;
  }

  .compact-mode .stats-bar,
  .compact-mode .topic-row,
  .compact-mode .panel,
  .compact-mode #topSecondaryBtns {
    display: none !important;
  }

  .compact-mode .card {
    padding: 12px;
  }

  .compact-mode .word-stage {
    padding: 14px 12px;
  }

  .compact-mode .word-main {
    font-size: 26px;
  }

  @media (max-width: 600px) {
    .stats-bar {
      grid-template-columns: repeat(2, 1fr);
    }
    .word-main {
      font-size: 28px;
    }
    .action-grid {
      grid-template-columns: 1fr;
    }
  }
</style>
</head>
<body class="{{ 'compact-mode' if state.get('compact_mode') else '' }}">
<div class="app-wrap">
  <div class="compact-exit-bar">
    <form method="post" action="/toggle-compact" style="margin:0;">
      <button type="submit" class="btn btn-soft">Exit Compact Mode</button>
    </form>
  </div>

  <div class="topbar">
    <div>
      <h1 class="brand-title">Vocabulary Study</h1>
      <div class="brand-sub">Learner: <strong>{{ user_id }}</strong> · Topic: <strong>{{ selected_topic }}</strong></div>
    </div>
    <div class="top-actions" id="topSecondaryBtns">
      <button type="button" class="btn btn-soft" onclick="togglePanel('panelAdd')">+ Add Word</button>
      <button type="button" class="btn btn-gold" onclick="startQuiz()">Quiz</button>
      <button type="button" class="btn btn-soft" onclick="togglePanel('panelBg')">Background</button>
      <button type="button" class="btn btn-soft" onclick="togglePanel('panelUser')">Switch User</button>
      <button type="button" class="btn btn-soft" onclick="togglePanel('panelPinGuide')">📌 Pin to Home</button>
      <form method="post" action="/toggle-compact" style="display:inline;margin:0;">
        <button type="submit" class="btn btn-primary">Compact Mode</button>
      </form>
    </div>
  </div>

  <div class="stats-bar">
    <div class="stat-box">
      <div class="stat-num">{{ stats.total_words }}</div>
      <div class="stat-label">Total Words</div>
    </div>
    <div class="stat-box">
      <div class="stat-num">{{ stats.mastered_count }}</div>
      <div class="stat-label">Mastered</div>
    </div>
    <div class="stat-box">
      <div class="stat-num">{{ stats.due_count }}</div>
      <div class="stat-label">To Review</div>
    </div>
    <div class="stat-box">
      <div class="stat-num">{{ stats.streak }}</div>
      <div class="stat-label">Streak</div>
    </div>
  </div>

  <div class="card">
    <div class="topic-row">
      <form method="post" action="/select-topic" style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:0;">
        <select name="topic" onchange="this.form.submit()">
          <option value="ALL" {{ 'selected' if selected_topic == 'ALL' else '' }}>All Topics ({{ word_list|length }})</option>
          {% for t in topic_list %}
          <option value="{{ t }}" {{ 'selected' if selected_topic == t else '' }}>{{ t }}</option>
          {% endfor %}
        </select>
      </form>

      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
        {% if selected_topic != 'ALL' %}
        <form method="post" action="/reset-topic" style="margin:0;" onsubmit="return confirm('Reset progress for this topic?');">
          <input type="hidden" name="topic" value="{{ selected_topic }}">
          <button type="submit" class="btn btn-danger">Reset Topic</button>
        </form>
        {% endif %}
      </div>
    </div>

    {% if current_word and current_word.get('word') %}
    <div class="word-stage">
      <div class="badge-row">
        <span class="badge">{{ current_word.get('topic', 'General') }}</span>
        {% if current_word.get('level') %}
        <span class="badge badge-gold">{{ current_word.get('level') }}</span>
        {% endif %}
        {% if current_word.get('mastered') %}
        <span class="badge badge-green">Mastered</span>
        {% endif %}
      </div>

      <div class="word-main" id="currentWordText">{{ current_word.get('word', '') }}</div>
      {% if current_word.get('ipa') %}
      <div class="ipa-text">{{ current_word.get('ipa') }}</div>
      {% endif %}

      <div class="audio-row">
        <button type="button" class="btn btn-primary" onclick="speakText(document.getElementById('currentWordText').innerText, 'en')">🔊 Listen Word</button>
        {% if current_word.get('example') %}
        <button type="button" class="btn btn-soft" onclick="speakText({{ current_word.get('example', '')|tojson }}, 'en')">🔉 Listen Example</button>
        {% endif %}
        <button type="button" class="btn btn-soft" onclick="toggleMeaning()">👁️ Show Meaning</button>
      </div>

      <div class="meaning-box" id="meaningBox">
        {% if current_word.get('pos') %}
        <div class="badge" style="margin-bottom:6px;">{{ current_word.get('pos') }}</div>
        {% endif %}
        <div class="meaning-vi">{{ current_word.get('meaning', '') }}</div>
        {% if current_word.get('example') %}
        <div class="example-box">
          <div><strong>Ex:</strong> {{ current_word.get('example') }}</div>
          {% if current_word.get('example_vi') %}
          <div style="margin-top:4px;">{{ current_word.get('example_vi') }}</div>
          {% endif %}
        </div>
        {% endif %}
      </div>

      <div class="action-grid">
        <form method="post" action="/review" style="margin:0;">
          <input type="hidden" name="word_id" value="{{ current_word.get('id') }}">
          <input type="hidden" name="topic" value="{{ selected_topic }}">
          <input type="hidden" name="result" value="forgot">
          <button type="submit" class="btn btn-danger btn-big" style="width:100%;">❌ Forgot</button>
        </form>

        <form method="post" action="/review" style="margin:0;">
          <input type="hidden" name="word_id" value="{{ current_word.get('id') }}">
          <input type="hidden" name="topic" value="{{ selected_topic }}">
          <input type="hidden" name="result" value="remembered">
          <button type="submit" class="btn btn-primary btn-big" style="width:100%;{% if current_word.get('mastered') %}background:#2E6F40;border-color:#2E6F40;{% endif %}">✅ Remembered</button>
        </form>
      </div>
    </div>
    {% else %}
    <div class="word-stage">
      <div style="font-size:16px;font-weight:700;margin-bottom:8px;">No vocabulary words in this topic yet.</div>
      <button type="button" class="btn btn-primary" onclick="togglePanel('panelAdd')">+ Add a New Word</button>
    </div>
    {% endif %}

    <!-- Add Word Panel -->
    <div class="panel" id="panelAdd">
      <h3 style="margin:0 0 10px;font-size:16px;">Add New Vocabulary Word</h3>
      <form method="post" action="/add-word">
        <div class="form-group">
          <label class="form-label">English word / phrase</label>
          <input type="text" name="word" required placeholder="e.g., boarding pass">
        </div>
        <div class="form-group">
          <label class="form-label">Meaning / translation</label>
          <input type="text" name="meaning" required placeholder="e.g., thẻ lên máy bay">
        </div>
        <div class="form-group">
          <label class="form-label">Topic</label>
          <input type="text" name="topic" value="{{ '' if selected_topic == 'ALL' else selected_topic }}" placeholder="e.g., Travel, Daily...">
        </div>
        <div class="form-group">
          <label class="form-label">Example sentence (optional)</label>
          <input type="text" name="example" placeholder="e.g., Please show your boarding pass at the gate.">
        </div>
        <div class="form-group">
          <label class="form-label">Example translation (optional)</label>
          <input type="text" name="example_vi" placeholder="e.g., Vui lòng xuất trình thẻ lên máy bay tại cổng.">
        </div>
        <div style="display:flex;gap:8px;justify-content:flex-end;">
          <button type="button" class="btn btn-soft" onclick="togglePanel('panelAdd')">Close</button>
          <button type="submit" class="btn btn-primary">Save Word</button>
        </div>
      </form>
    </div>

    <!-- Background Panel -->
    <div class="panel" id="panelBg">
      <h3 style="margin:0 0 10px;font-size:16px;">Change Background</h3>
      <form method="post" action="/change-bg" enctype="multipart/form-data" style="margin-bottom:10px;">
        <div class="form-group">
          <label class="form-label">Choose image (PNG, JPG, JPEG, WEBP)</label>
          <input type="file" name="bg_file" accept=".png,.jpg,.jpeg,.webp,image/*" required>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button type="submit" class="btn btn-primary">Upload Background</button>
          <button type="button" class="btn btn-soft" onclick="togglePanel('panelBg')">Close</button>
        </div>
      </form>
      <form method="post" action="/reset-bg" style="margin:0;">
        <button type="submit" class="btn btn-soft">Reset to Default Background</button>
      </form>
    </div>

    <!-- Switch User Panel -->
    <div class="panel" id="panelUser">
      <h3 style="margin:0 0 10px;font-size:16px;">Switch Learner Profile</h3>
      <form method="post" action="/switch-user">
        <div class="form-group">
          <label class="form-label">Username / profile ID</label>
          <input type="text" name="user_id" value="{{ user_id }}" required placeholder="e.g., cebio">
        </div>
        <div style="display:flex;gap:8px;">
          <button type="submit" class="btn btn-primary">Switch User</button>
          <button type="button" class="btn btn-soft" onclick="togglePanel('panelUser')">Close</button>
        </div>
      </form>
    </div>

    <!-- Quiz Panel -->
    <div class="panel" id="panelQuiz">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
        <h3 style="margin:0;font-size:16px;">Quick Quiz</h3>
        <button type="button" class="btn btn-soft" onclick="togglePanel('panelQuiz')">Close</button>
      </div>
      <div id="quizContent"></div>
    </div>

    <!-- Pin to Home Screen Guide Panel (Vietnamese) -->
    <div class="panel" id="panelPinGuide">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
        <h3 style="margin:0;font-size:16px;">Hướng dẫn ghim web ra màn hình chính</h3>
        <button type="button" class="btn btn-soft" onclick="togglePanel('panelPinGuide')">Đóng</button>
      </div>
      <div style="font-size:14px;line-height:1.55;color:var(--ink);">
        <div style="margin-bottom:12px;">
          <div style="font-weight:800;color:var(--brown-dark);margin-bottom:4px;">1. Trên iPhone / iPad (iOS - Safari)</div>
          <ol style="margin:4px 0 0 18px;padding:0;">
            <li>Mở trang web bằng trình duyệt <strong>Safari</strong>.</li>
            <li>Nhấn vào biểu tượng <strong>Chia sẻ</strong> (ô vuông có mũi tên hướng lên ở thanh dưới hoặc thanh địa chỉ).</li>
            <li>Cuộn xuống và chọn <strong>Thêm vào MH chính</strong> (<em>Add to Home Screen</em>).</li>
            <li>Nhấn <strong>Thêm</strong> ở góc trên bên phải để hoàn tất.</li>
          </ol>
        </div>
        <div>
          <div style="font-weight:800;color:var(--brown-dark);margin-bottom:4px;">2. Trên điện thoại Android (Chrome / Cốc Cốc)</div>
          <ol style="margin:4px 0 0 18px;padding:0;">
            <li>Mở trang web bằng trình duyệt <strong>Chrome</strong> (hoặc Cốc Cốc).</li>
            <li>Nhấn vào biểu tượng <strong>Menu ba chấm</strong> (<strong>⋮</strong>) ở góc trên bên phải.</li>
            <li>Chọn <strong>Thêm vào màn hình chính</strong> (<em>Add to Home screen</em>) hoặc <strong>Cài đặt ứng dụng</strong>.</li>
            <li>Xác nhận <strong>Thêm</strong> / <strong>Cài đặt</strong> để đưa biểu tượng ra màn hình chính.</li>
          </ol>
        </div>
      </div>
    </div>
  </div>
</div>

<audio id="audioPlayer" preload="none"></audio>

<script>
  const ALL_WORDS = {{ word_list|tojson }};
  const FILTERED_WORDS = {{ filtered_words|tojson }};
  const ANSWER_BANK = {{ answer_bank|tojson }};
  let currentAudio = null;

  function togglePanel(id) {
    const panels = document.querySelectorAll(".panel");
    panels.forEach(p => {
      if (p.id === id) {
        p.classList.toggle("show");
      } else {
        p.classList.remove("show");
      }
    });
  }

  function toggleMeaning() {
    const box = document.getElementById("meaningBox");
    if (box) box.classList.toggle("show");
  }

  async function speakText(text, lang = "en") {
    const clean = (text || "").trim();
    if (!clean) return;

    if (currentAudio) {
      currentAudio.pause();
      currentAudio.currentTime = 0;
    }

    try {
      const res = await fetch("/api/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: clean, lang: lang })
      });
      if (res.ok) {
        const data = await res.json();
        if (data && data.url) {
          const player = document.getElementById("audioPlayer");
          player.src = data.url;
          currentAudio = player;
          await player.play();
          return;
        }
      }
    } catch (e) {
      // Fallback to browser speechSynthesis
    }

    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(clean);
      utter.lang = lang === "vi" ? "vi-VN" : "en-US";
      window.speechSynthesis.speak(utter);
    }
  }

  let currentQuizCorrectAnswer = "";
  let currentQuizWord = "";

  function startQuiz() {
    const panel = document.getElementById("panelQuiz");
    const container = document.getElementById("quizContent");
    if (!panel || !container) return;

    document.querySelectorAll(".panel").forEach(p => {
      if (p.id !== "panelQuiz") p.classList.remove("show");
    });
    panel.classList.add("show");

    const sourceList = (Array.isArray(FILTERED_WORDS) && FILTERED_WORDS.length > 0)
      ? FILTERED_WORDS
      : (Array.isArray(ALL_WORDS) ? ALL_WORDS : []);
    const pool = sourceList.filter(w => w && w.word && w.meaning);

    if (!pool.length) {
      container.innerHTML = "<div style='font-size:14px;color:var(--muted);'>Not enough vocabulary words to generate a quiz question.</div>";
      return;
    }

    const item = pool[Math.floor(Math.random() * pool.length)];
    currentQuizWord = String(item.word || "");
    currentQuizCorrectAnswer = String(item.meaning || "");

    const distractorSource = (Array.isArray(ANSWER_BANK) && ANSWER_BANK.length > 0)
      ? ANSWER_BANK
      : pool.map(w => w.meaning);
    const distractorPool = [...new Set(distractorSource.filter(m => m && String(m) !== currentQuizCorrectAnswer))];
    const shuffledDistractors = distractorPool.sort(() => Math.random() - 0.5).slice(0, 3);
    const choices = [currentQuizCorrectAnswer, ...shuffledDistractors].sort(() => Math.random() - 0.5);

    let html = `
      <div style="margin-bottom:10px;font-size:14px;color:var(--muted);">Choose the correct meaning for:</div>
      <div style="font-size:22px;font-weight:800;color:var(--brown-dark);margin-bottom:12px;">
        ${escapeHtml(currentQuizWord)}
        <button type="button" class="btn btn-soft" id="quizListenBtn" style="margin-left:8px;padding:5px 10px;">🔊</button>
      </div>
    `;

    choices.forEach((opt, idx) => {
      html += `<button type="button" class="quiz-option" data-idx="${idx}" data-answer="${escapeAttr(opt)}">${escapeHtml(opt)}</button>`;
    });

    html += `<div id="quizFeedback" style="margin-top:8px;font-size:13px;font-weight:700;"></div>`;
    html += `<div style="margin-top:10px;"><button type="button" class="btn btn-gold" id="quizNextBtn">Next Question</button></div>`;
    container.innerHTML = html;

    const listenBtn = document.getElementById("quizListenBtn");
    if (listenBtn) {
      listenBtn.addEventListener("click", () => speakText(currentQuizWord, "en"));
    }

    const optionBtns = container.querySelectorAll(".quiz-option");
    optionBtns.forEach(btn => {
      btn.addEventListener("click", () => {
        const chosen = btn.dataset.answer || "";
        selectAnswer(btn, chosen === currentQuizCorrectAnswer, currentQuizCorrectAnswer);
      });
    });

    const nextBtn = document.getElementById("quizNextBtn");
    if (nextBtn) {
      nextBtn.addEventListener("click", startQuiz);
    }
  }

  function selectAnswer(btn, isCorrect, correctAnswer) {
    const allBtns = document.querySelectorAll("#quizContent .quiz-option");
    allBtns.forEach(b => {
      b.disabled = true;
      if ((b.dataset.answer || "") === correctAnswer) {
        b.classList.add("correct");
      }
    });

    const fb = document.getElementById("quizFeedback");
    if (isCorrect) {
      btn.classList.add("correct");
      if (fb) {
        fb.style.color = "var(--green)";
        fb.innerText = "Correct!";
      }
    } else {
      btn.classList.add("wrong");
      if (fb) {
        fb.style.color = "var(--red)";
        fb.innerText = "Incorrect. The correct answer is: " + correctAnswer;
      }
    }
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function escapeAttr(str) {
    return escapeHtml(str).replace(/'/g, "&#39;");
  }
</script>
</body>
</html>
"""


@app.route("/")
def home():
    user_id = request.cookies.get("vocab_user_id", "default")
    word_list = _load_and_normalize_data()
    state = _read_user_state(user_id)
    state = _normalize_state(state, word_list)
    _write_user_state(user_id, state)

    selected_topic = state.get("selected_topic", "ALL")
    topic_list = get_topic_list(word_list)
    filtered_words = get_words_in_topic(word_list, selected_topic)
    current_word = get_current_word(word_list, state)

    stats = get_stats(word_list, selected_topic)
    memory_metrics = get_memory_metrics(word_list, selected_topic)
    review_schedule = compute_review_schedule(word_list, selected_topic)
    topic_completed = is_topic_completed(word_list, selected_topic)
    leaderboard = get_leaderboard(word_list)

    answer_bank = []
    for w in word_list:
        m = (w.get("meaning") or "").strip()
        if m and m not in answer_bank:
            answer_bank.append(m)

    bg_image = state.get("bg_image") or DEFAULT_BG_IMAGE

    resp = make_response(
        render_template_string(
            HTML_TEMPLATE,
            user_id=user_id,
            word_list=word_list,
            filtered_words=filtered_words,
            topic_list=topic_list,
            selected_topic=selected_topic,
            current_word=current_word,
            state=state,
            stats=stats,
            memory_metrics=memory_metrics,
            review_schedule=review_schedule,
            topic_completed=topic_completed,
            leaderboard=leaderboard,
            answer_bank=answer_bank,
            bg_image=bg_image,
        )
    )
    if not request.cookies.get("vocab_user_id"):
        resp.set_cookie("vocab_user_id", user_id, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


@app.route("/exit-compact", methods=["GET", "POST"])
def exit_compact():
    user_id = request.cookies.get("vocab_user_id", "default")
    state = _read_user_state(user_id)
    state["compact_mode"] = False
    _write_user_state(user_id, state)
    return redirect("/")


@app.route("/select-topic", methods=["POST"])
def select_topic():
    user_id = request.cookies.get("vocab_user_id", "default")
    word_list = _load_and_normalize_data()
    state = _read_user_state(user_id)

    topic = (request.form.get("topic") or "ALL").strip()
    topic_list = get_topic_list(word_list)
    if topic != "ALL" and topic not in topic_list:
        topic = "ALL"

    state["selected_topic"] = topic
    filtered = get_words_in_topic(word_list, topic)
    state["current_word_id"] = filtered[0]["id"] if filtered else None

    _write_user_state(user_id, state)
    return redirect("/")


@app.route("/review", methods=["POST"])
def review():
    user_id = request.cookies.get("vocab_user_id", "default")
    word_list = _load_and_normalize_data()
    state = _read_user_state(user_id)

    result = (request.form.get("result") or "").strip()
    selected_topic = (request.form.get("topic") or state.get("selected_topic") or "ALL").strip()
    try:
        word_id = int(request.form.get("word_id"))
    except (TypeError, ValueError):
        word_id = state.get("current_word_id")

    remembered = result == "remembered"
    if word_id is not None:
        state["current_word_id"] = word_id
    state["selected_topic"] = selected_topic

    update_after_review(word_list, state, remembered)

    if not remembered and word_id is not None and get_word_by_id(word_list, word_id) is not None:
        state["current_word_id"] = word_id

    state["selected_topic"] = selected_topic
    save_data(DATA_FILE_PATH, word_list)
    _write_user_state(user_id, state)
    return redirect("/")


@app.route("/add-word", methods=["POST"])
def add_word():
    user_id = request.cookies.get("vocab_user_id", "default")
    word_list = _load_and_normalize_data()
    state = _read_user_state(user_id)

    word = _clean_word_str(request.form.get("word", ""))
    meaning = _clean_meaning_str(request.form.get("meaning", ""))
    topic = (request.form.get("topic") or "").strip() or "General"
    example = _clean_example_str(request.form.get("example", ""))
    example_vi = _clean_meaning_str(request.form.get("example_vi", ""))

    if word and meaning:
        new_word = create_new_word(
            word_list,
            word=word,
            meaning=meaning,
            topic=topic,
            example=example,
            example_vi=example_vi,
        )
        if isinstance(new_word, dict) and "id" in new_word:
            word_list = _normalize_word_list(word_list)
            save_data(DATA_FILE_PATH, word_list)
            if not state.get("compact_mode"):
                state["selected_topic"] = topic
                state["current_word_id"] = new_word["id"]
            _write_user_state(user_id, state)

    return redirect("/")


@app.route("/reset-topic", methods=["POST"])
def route_reset_topic():
    user_id = request.cookies.get("vocab_user_id", "default")
    word_list = _load_and_normalize_data()
    state = _read_user_state(user_id)
    topic = (request.form.get("topic") or state.get("selected_topic") or "ALL").strip()

    reset_topic(word_list, state, topic)
    save_data(DATA_FILE_PATH, word_list)
    _write_user_state(user_id, state)
    return redirect("/")


@app.route("/toggle-compact", methods=["POST"])
def toggle_compact():
    user_id = request.cookies.get("vocab_user_id", "default")
    state = _read_user_state(user_id)
    state["compact_mode"] = not bool(state.get("compact_mode"))
    _write_user_state(user_id, state)
    return redirect("/")


@app.route("/change-bg", methods=["POST"])
def change_bg():
    user_id = request.cookies.get("vocab_user_id", "default")
    state = _read_user_state(user_id)

    bg_file = request.files.get("bg_file")
    if _is_valid_image_file(bg_file):
        original_name = secure_filename(bg_file.filename)
        ext = original_name.rsplit(".", 1)[1].lower()
        clean_user = "".join(c for c in user_id if c.isalnum()) or "default"
        hash_code = hashlib.md5(f"{clean_user}_{os.urandom(8).hex()}".encode("utf-8")).hexdigest()[:10]
        saved_name = f"bg_{clean_user}_{hash_code}.{ext}"
        save_path = os.path.join(UPLOAD_DIR, saved_name)
        try:
            bg_file.save(save_path)
            _delete_old_bg_file(state.get("bg_image", ""))
            state["bg_image"] = f"/static/uploads/{saved_name}"
            _write_user_state(user_id, state)
        except Exception as err:
            print("Error saving background image:", err)

    return redirect("/")


@app.route("/reset-bg", methods=["POST"])
def reset_bg():
    user_id = request.cookies.get("vocab_user_id", "default")
    state = _read_user_state(user_id)
    _delete_old_bg_file(state.get("bg_image", ""))
    state["bg_image"] = DEFAULT_BG_IMAGE
    _write_user_state(user_id, state)
    return redirect("/")


@app.route("/switch-user", methods=["POST"])
def switch_user():
    input_user = (request.form.get("user_id") or "").strip()
    clean_user = "".join(c for c in input_user if c.isalnum() or c in ("_", "-")).strip("_-")
    if not clean_user:
        clean_user = "default"
    clean_user = clean_user[:32]

    word_list = _load_and_normalize_data()
    state = _read_user_state(clean_user)
    state = _normalize_state(state, word_list)
    _write_user_state(clean_user, state)

    resp = make_response(redirect("/"))
    resp.set_cookie("vocab_user_id", clean_user, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


@app.route("/api/tts", methods=["POST"])
def api_tts():
    data = request.get_json(silent=True) or {}
    text = (data.get("text") or "").strip()
    lang = (data.get("lang") or "en").strip().lower()
    if not text:
        return jsonify({"ok": False, "error": "Missing text to synthesize"}), 400
    url = _get_or_create_mp3(text, lang=lang)
    if not url:
        return jsonify({"ok": False, "error": "Failed to generate audio"}), 500
    return jsonify({"ok": True, "url": url})


@app.route("/manifest.json")
def manifest():
    data = {
        "name": "Học Từ Vựng Theo Chủ Đề",
        "short_name": "Học Từ Vựng",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#3B2314",
        "theme_color": "#3B2314",
        "icons": [
            {
                "src": "/static/icon-192.png",
                "sizes": "192x192",
                "type": "image/png",
            },
            {
                "src": "/static/icon-512.png",
                "sizes": "512x512",
                "type": "image/png",
            },
        ],
    }
    return jsonify(data)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
