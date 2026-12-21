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
    tai_du_lieu,
    luu_du_lieu,
    tai_trang_thai,
    luu_trang_thai,
    tao_tu_moi,
    lay_tu_hien_tai,
    lay_tu_theo_id,
    cap_nhat_sau_thao_tac,
    lay_thong_ke,
    lay_danh_sach_chu_de,
    lay_tu_trong_chu_de,
    lay_tinh_kha_nang,
    tinh_chu_ky_on_tap,
    lay_bang_xep_hang,
    kiem_tra_hoan_thanh_chu_de,
    dat_lai_chu_de,
)

app = Flask(__name__)

DATA_DIR = os.environ.get("DATA_DIR", ".")
os.makedirs(DATA_DIR, exist_ok=True)

DUONG_DAN_DU_LIEU = os.path.join(DATA_DIR, "words_travel.json")
THU_MUC_UPLOAD = os.path.join("static", "uploads")
THU_MUC_CACHE_MP3 = os.path.join("static", "audio_cache")
os.makedirs(THU_MUC_UPLOAD, exist_ok=True)
os.makedirs(THU_MUC_CACHE_MP3, exist_ok=True)

ANH_NEN_MAC_DINH = "/static/bg_default.jpg"
DINH_DANG_ANH_CHO_PHEP = {"png", "jpg", "jpeg", "webp"}

DU_LIEU_MAU_MAC_DINH = [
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


def _lay_duong_dan_trang_thai(user_id: str) -> str:
    ma_sach = "".join(c for c in (user_id or "") if c.isalnum())
    if not ma_sach:
        ma_sach = "default"
    return os.path.join(DATA_DIR, f"state_{ma_sach}.json")


def _doc_trang_thai_nguoi_dung(user_id: str) -> dict:
    duong_dan = _lay_duong_dan_trang_thai(user_id)
    if os.path.exists(duong_dan):
        try:
            with open(duong_dan, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    merged = tai_trang_thai()
                    merged.update(data)
                    return merged
        except Exception as err:
            print("Loi doc state nguoi dung:", err)
    return tai_trang_thai()


def _ghi_trang_thai_nguoi_dung(user_id: str, trang_thai: dict) -> None:
    duong_dan = _lay_duong_dan_trang_thai(user_id)
    try:
        with open(duong_dan, "w", encoding="utf-8") as f:
            json.dump(trang_thai, f, ensure_ascii=False, indent=2)
    except Exception as err:
        print("Loi ghi state nguoi dung:", err)


def _xoa_file_anh_cu(anh_nen_hien_tai: str) -> None:
    if not anh_nen_hien_tai or anh_nen_hien_tai == ANH_NEN_MAC_DINH:
        return
    prefix = "/static/uploads/"
    if anh_nen_hien_tai.startswith(prefix):
        ten_file = secure_filename(anh_nen_hien_tai[len(prefix):])
        if ten_file:
            duong_dan = os.path.join(THU_MUC_UPLOAD, ten_file)
            if os.path.isfile(duong_dan):
                try:
                    os.remove(duong_dan)
                except Exception as err:
                    print("Loi xoa anh nen cu:", err)


def _kiem_tra_file_anh_hop_le(file_storage) -> bool:
    if not file_storage or not file_storage.filename:
        return False
    ten_file = secure_filename(file_storage.filename)
    if "." not in ten_file:
        return False
    ext = ten_file.rsplit(".", 1)[1].lower()
    if ext not in DINH_DANG_ANH_CHO_PHEP:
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


def _lam_sach_tu_chuoi(text: str) -> str:
    s = (text or "").strip()
    s = re.sub(r"\s*\([^)]*\)\s*", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _lam_sach_nghia_chuoi(text: str) -> str:
    s = (text or "").strip()
    s = re.sub(r"\s*\([^)]*\)\s*", " ", s)
    s = re.sub(r"\s*/\s*", " / ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _lam_sach_vi_du_chuoi(text: str) -> str:
    s = (text or "").strip()
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _chuan_hoa_du_lieu_tu(danh_sach_tu: list) -> list:
    if not isinstance(danh_sach_tu, list):
        return []
    ket_qua = []
    for idx, tu in enumerate(danh_sach_tu, start=1):
        if not isinstance(tu, dict):
            continue
        item = dict(tu)
        if "id" not in item or item["id"] is None:
            item["id"] = idx
        item["word"] = _lam_sach_tu_chuoi(item.get("word", ""))
        item["meaning"] = _lam_sach_nghia_chuoi(item.get("meaning", ""))
        item["topic"] = (item.get("topic") or "General").strip() or "General"
        if "example" in item and item["example"] is not None:
            item["example"] = _lam_sach_vi_du_chuoi(item.get("example", ""))
        if "example_vi" in item and item["example_vi"] is not None:
            item["example_vi"] = _lam_sach_nghia_chuoi(item.get("example_vi", ""))
        ket_qua.append(item)
    return ket_qua


def _tai_va_chuan_hoa_du_lieu() -> list:
    file_ton_tai = os.path.exists(DUONG_DAN_DU_LIEU)
    danh_sach_tu = tai_du_lieu(DUONG_DAN_DU_LIEU)
    if not file_ton_tai and not danh_sach_tu:
        mau = [dict(t) for t in DU_LIEU_MAU_MAC_DINH]
        luu_du_lieu(DUONG_DAN_DU_LIEU, mau)
        return _chuan_hoa_du_lieu_tu(mau)
    return _chuan_hoa_du_lieu_tu(danh_sach_tu)


def _chuan_hoa_trang_thai(trang_thai: dict, danh_sach_tu: list) -> dict:
    if not isinstance(trang_thai, dict):
        trang_thai = tai_trang_thai()

    ds_chu_de = lay_danh_sach_chu_de(danh_sach_tu)
    chu_de_hien_tai = trang_thai.get("chu_de_dang_chon", "ALL")

    if chu_de_hien_tai != "ALL" and chu_de_hien_tai not in ds_chu_de:
        chu_de_hien_tai = "ALL"
        trang_thai["chu_de_dang_chon"] = "ALL"

    tu_hien_tai = lay_tu_hien_tai(danh_sach_tu, trang_thai)
    if tu_hien_tai is not None:
        trang_thai["tu_hien_tai_id"] = tu_hien_tai.get("id")
    else:
        trang_thai["tu_hien_tai_id"] = None

    return trang_thai


def _lay_hoac_tao_mp3(text: str, lang: str = "en") -> str | None:
    clean_text = (text or "").strip()
    if not clean_text:
        return None
    clean_text = clean_text[:200]
    lang = "vi" if lang == "vi" else "en"

    key = hashlib.md5(f"{lang}:{clean_text}".encode("utf-8")).hexdigest()
    filename = f"{key}.mp3"
    filepath = os.path.join(THU_MUC_CACHE_MP3, filename)

    if os.path.exists(filepath) and os.path.getsize(filepath) > 0:
        return f"/static/audio_cache/{filename}"

    if gTTS is not None:
        try:
            tts = gTTS(text=clean_text, lang=lang)
            tts.save(filepath)
            if os.path.exists(filepath) and os.path.getsize(filepath) > 0:
                return f"/static/audio_cache/{filename}"
        except Exception as err:
            print("Loi gTTS:", err)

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
        print("Loi tai mp3 fallback:", err)

    return None


GIAO_DIEN = r"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<meta name="theme-color" content="#3B2314">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="Vocab Study">
<link rel="manifest" href="/manifest.json">
<title>Học Từ Vựng Theo Chủ Đề</title>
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

  .quiz-option.dung {
    background: var(--green-bg);
    border-color: var(--green);
    color: var(--green);
  }

  .quiz-option.sai {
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
<body class="{{ 'compact-mode' if trang_thai.get('che_do_gon') else '' }}">
<div class="app-wrap">
  <div class="compact-exit-bar">
    <form method="post" action="/doi-che-do-gon" style="margin:0;">
      <button type="submit" class="btn btn-soft">Thoát gọn 1 từ</button>
    </form>
  </div>

  <div class="topbar">
    <div>
      <h1 class="brand-title">Học Từ Vựng</h1>
      <div class="brand-sub">Người học: <strong>{{ user_id }}</strong> · Chủ đề: <strong>{{ chu_de_dang_chon }}</strong></div>
    </div>
    <div class="top-actions" id="topSecondaryBtns">
      <button type="button" class="btn btn-soft" onclick="togglePanel('panelAdd')">+ Thêm từ</button>
      <button type="button" class="btn btn-gold" onclick="batDauTest()">Trắc nghiệm</button>
      <button type="button" class="btn btn-soft" onclick="togglePanel('panelBg')">Đổi nền</button>
      <button type="button" class="btn btn-soft" onclick="togglePanel('panelUser')">Đổi người dùng</button>
      <form method="post" action="/doi-che-do-gon" style="display:inline;margin:0;">
        <button type="submit" class="btn btn-primary">Gọn 1 từ</button>
      </form>
    </div>
  </div>

  <div class="stats-bar">
    <div class="stat-box">
      <div class="stat-num">{{ thong_ke.tong_so_tu }}</div>
      <div class="stat-label">Tổng từ</div>
    </div>
    <div class="stat-box">
      <div class="stat-num">{{ thong_ke.da_thuoc }}</div>
      <div class="stat-label">Đã nhớ</div>
    </div>
    <div class="stat-box">
      <div class="stat-num">{{ thong_ke.can_on }}</div>
      <div class="stat-label">Cần ôn</div>
    </div>
    <div class="stat-box">
      <div class="stat-num">{{ thong_ke.chuoi_dung }}</div>
      <div class="stat-label">Chuỗi nhớ</div>
    </div>
  </div>

  <div class="card">
    <div class="topic-row">
      <form method="post" action="/chon-chu-de" style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:0;">
        <select name="chu_de" onchange="this.form.submit()">
          <option value="ALL" {{ 'selected' if chu_de_dang_chon == 'ALL' else '' }}>Tất cả chủ đề ({{ danh_sach_tu|length }})</option>
          {% for cd in ds_chu_de %}
          <option value="{{ cd }}" {{ 'selected' if chu_de_dang_chon == cd else '' }}>{{ cd }}</option>
          {% endfor %}
        </select>
      </form>

      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
        {% if chu_de_dang_chon != 'ALL' %}
        <form method="post" action="/dat-lai-chu-de" style="margin:0;" onsubmit="return confirm('Đặt lại tiến độ chủ đề này?');">
          <input type="hidden" name="chu_de" value="{{ chu_de_dang_chon }}">
          <button type="submit" class="btn btn-danger">Đặt lại chủ đề</button>
        </form>
        {% endif %}
      </div>
    </div>

    {% if tu_hien_tai and tu_hien_tai.get('word') %}
    <div class="word-stage">
      <div class="badge-row">
        <span class="badge">{{ tu_hien_tai.get('topic', 'Chung') }}</span>
        {% if tu_hien_tai.get('level') %}
        <span class="badge badge-gold">{{ tu_hien_tai.get('level') }}</span>
        {% endif %}
        {% if tu_hien_tai.get('mastered') %}
        <span class="badge badge-green">Đã nhớ</span>
        {% endif %}
      </div>

      <div class="word-main" id="currentWordText">{{ tu_hien_tai.get('word', '') }}</div>
      {% if tu_hien_tai.get('ipa') %}
      <div class="ipa-text">{{ tu_hien_tai.get('ipa') }}</div>
      {% endif %}

      <div class="audio-row">
        <button type="button" class="btn btn-primary" onclick="phatAm(document.getElementById('currentWordText').innerText, 'en')">🔊 Nghe từ</button>
        {% if tu_hien_tai.get('example') %}
        <button type="button" class="btn btn-soft" onclick="phatAm({{ tu_hien_tai.get('example', '')|tojson }}, 'en')">🔉 Nghe ví dụ</button>
        {% endif %}
        <button type="button" class="btn btn-soft" onclick="toggleMeaning()">👁️ Xem nghĩa</button>
      </div>

      <div class="meaning-box" id="meaningBox">
        {% if tu_hien_tai.get('pos') %}
        <div class="badge" style="margin-bottom:6px;">{{ tu_hien_tai.get('pos') }}</div>
        {% endif %}
        <div class="meaning-vi">{{ tu_hien_tai.get('meaning', '') }}</div>
        {% if tu_hien_tai.get('example') %}
        <div class="example-box">
          <div><strong>VD:</strong> {{ tu_hien_tai.get('example') }}</div>
          {% if tu_hien_tai.get('example_vi') %}
          <div style="margin-top:4px;">{{ tu_hien_tai.get('example_vi') }}</div>
          {% endif %}
        </div>
        {% endif %}
      </div>

      <div class="action-grid">
        <form method="post" action="/thao-tac" style="margin:0;">
          <input type="hidden" name="word_id" value="{{ tu_hien_tai.get('id') }}">
          <input type="hidden" name="chu_de" value="{{ chu_de_dang_chon }}">
          <input type="hidden" name="ket_qua" value="chua_nho">
          <button type="submit" class="btn btn-danger btn-big" style="width:100%;">❌ Chưa nhớ</button>
        </form>

        <form method="post" action="/thao-tac" style="margin:0;">
          <input type="hidden" name="word_id" value="{{ tu_hien_tai.get('id') }}">
          <input type="hidden" name="chu_de" value="{{ chu_de_dang_chon }}">
          <input type="hidden" name="ket_qua" value="da_nho">
          <button type="submit" class="btn btn-primary btn-big" style="width:100%;{% if tu_hien_tai.get('mastered') %}background:#2E6F40;border-color:#2E6F40;{% endif %}">✅ Đã nhớ</button>
        </form>
      </div>
    </div>
    {% else %}
    <div class="word-stage">
      <div style="font-size:16px;font-weight:700;margin-bottom:8px;">Chưa có từ vựng nào trong chủ đề này.</div>
      <button type="button" class="btn btn-primary" onclick="togglePanel('panelAdd')">+ Thêm từ mới ngay</button>
    </div>
    {% endif %}

    <!-- Panel Thêm từ -->
    <div class="panel" id="panelAdd">
      <h3 style="margin:0 0 10px;font-size:16px;">Thêm từ vựng mới</h3>
      <form method="post" action="/them-tu">
        <div class="form-group">
          <label class="form-label">Từ / cụm từ tiếng Anh</label>
          <input type="text" name="word" required placeholder="Ví dụ: boarding pass">
        </div>
        <div class="form-group">
          <label class="form-label">Nghĩa tiếng Việt</label>
          <input type="text" name="meaning" required placeholder="Ví dụ: thẻ lên máy bay">
        </div>
        <div class="form-group">
          <label class="form-label">Chủ đề</label>
          <input type="text" name="topic" value="{{ '' if chu_de_dang_chon == 'ALL' else chu_de_dang_chon }}" placeholder="Ví dụ: Travel, Daily...">
        </div>
        <div class="form-group">
          <label class="form-label">Câu ví dụ (tuỳ chọn)</label>
          <input type="text" name="example" placeholder="Ví dụ: Please show your boarding pass at the gate.">
        </div>
        <div class="form-group">
          <label class="form-label">Dịch ví dụ (tuỳ chọn)</label>
          <input type="text" name="example_vi" placeholder="Ví dụ: Vui lòng xuất trình thẻ lên máy bay tại cổng.">
        </div>
        <div style="display:flex;gap:8px;justify-content:flex-end;">
          <button type="button" class="btn btn-soft" onclick="togglePanel('panelAdd')">Đóng</button>
          <button type="submit" class="btn btn-primary">Lưu từ</button>
        </div>
      </form>
    </div>

    <!-- Panel Đổi ảnh nền -->
    <div class="panel" id="panelBg">
      <h3 style="margin:0 0 10px;font-size:16px;">Đổi ảnh nền</h3>
      <form method="post" action="/doi-anh-nen" enctype="multipart/form-data" style="margin-bottom:10px;">
        <div class="form-group">
          <label class="form-label">Chọn ảnh (PNG, JPG, JPEG, WEBP)</label>
          <input type="file" name="bg_file" accept=".png,.jpg,.jpeg,.webp,image/*" required>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button type="submit" class="btn btn-primary">Tải ảnh nền lên</button>
          <button type="button" class="btn btn-soft" onclick="togglePanel('panelBg')">Đóng</button>
        </div>
      </form>
      <form method="post" action="/reset-anh-nen" style="margin:0;">
        <button type="submit" class="btn btn-soft">Về ảnh nền mặc định</button>
      </form>
    </div>

    <!-- Panel Đổi người dùng -->
    <div class="panel" id="panelUser">
      <h3 style="margin:0 0 10px;font-size:16px;">Chuyển hồ sơ người học</h3>
      <form method="post" action="/doi-nguoi-dung">
        <div class="form-group">
          <label class="form-label">Tên / mã người dùng</label>
          <input type="text" name="user_id" value="{{ user_id }}" required placeholder="Ví dụ: cebio">
        </div>
        <div style="display:flex;gap:8px;">
          <button type="submit" class="btn btn-primary">Chuyển người dùng</button>
          <button type="button" class="btn btn-soft" onclick="togglePanel('panelUser')">Đóng</button>
        </div>
      </form>
    </div>

    <!-- Panel Trắc nghiệm -->
    <div class="panel" id="panelQuiz">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
        <h3 style="margin:0;font-size:16px;">Trắc nghiệm nhanh</h3>
        <button type="button" class="btn btn-soft" onclick="togglePanel('panelQuiz')">Đóng</button>
      </div>
      <div id="quizContent"></div>
    </div>
  </div>
</div>

<audio id="audioPlayer" preload="none"></audio>

<script>
  const DANH_SACH_TU = {{ danh_sach_tu_loc|tojson }};
  const NGAN_HANG_DAP_AN = {{ ngan_hang_dap_an|tojson }};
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

  async function phatAm(text, lang = "en") {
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
      // Fallback sang speechSynthesis
    }

    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(clean);
      utter.lang = lang === "vi" ? "vi-VN" : "en-US";
      window.speechSynthesis.speak(utter);
    }
  }

  function batDauTest() {
    const panel = document.getElementById("panelQuiz");
    const container = document.getElementById("quizContent");
    if (!panel || !container) return;

    document.querySelectorAll(".panel").forEach(p => {
      if (p.id !== "panelQuiz") p.classList.remove("show");
    });
    panel.classList.add("show");

    const pool = DANH_SACH_TU.filter(t => t.word && t.meaning);
    if (!pool.length) {
      container.innerHTML = "<div style='font-size:14px;color:var(--muted);'>Chưa có đủ từ vựng để tạo câu hỏi trắc nghiệm.</div>";
      return;
    }

    const item = pool[Math.floor(Math.random() * pool.length)];
    const dapAnDung = item.meaning;

    const nhieuPool = NGAN_HANG_DAP_AN.filter(m => m && m !== dapAnDung);
    const shuffledDistractors = [...nhieuPool].sort(() => Math.random() - 0.5).slice(0, 3);
    const luaChon = [dapAnDung, ...shuffledDistractors].sort(() => Math.random() - 0.5);

    let html = `
      <div style="margin-bottom:10px;font-size:14px;color:var(--muted);">Chọn nghĩa đúng cho từ:</div>
      <div style="font-size:22px;font-weight:800;color:var(--brown-dark);margin-bottom:12px;">
        ${escapeHtml(item.word)}
        <button type="button" class="btn btn-soft" style="margin-left:8px;padding:5px 10px;" onclick="phatAm(${JSON.stringify(item.word)}, 'en')">🔊</button>
      </div>
    `;

    luaChon.forEach((opt, idx) => {
      html += `<button type="button" class="quiz-option" data-idx="${idx}" data-dap-an="${escapeAttr(opt)}" onclick="chonDapAn(this, ${idx === luaChon.indexOf(dapAnDung)}, ${JSON.stringify(dapAnDung)})">${escapeHtml(opt)}</button>`;
    });

    html += `<div id="quizFeedback" style="margin-top:8px;font-size:13px;font-weight:700;"></div>`;
    html += `<div style="margin-top:10px;"><button type="button" class="btn btn-gold" onclick="batDauTest()">Câu tiếp theo</button></div>`;
    container.innerHTML = html;
  }

  function chonDapAn(btn, laDung, dapAnDung) {
    const allBtns = document.querySelectorAll("#quizContent .quiz-option");
    allBtns.forEach(b => {
      b.disabled = true;
      if (b.dataset.dapAn === dapAnDung) {
        b.classList.add("dung");
      }
    });

    const fb = document.getElementById("quizFeedback");
    if (laDung) {
      btn.classList.add("dung");
      if (fb) {
        fb.style.color = "var(--green)";
        fb.innerText = "Chính xác!";
      }
    } else {
      btn.classList.add("sai");
      if (fb) {
        fb.style.color = "var(--red)";
        fb.innerText = "Chưa đúng. Đáp án đúng là: " + dapAnDung;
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
def trang_chu():
    user_id = request.cookies.get("vocab_user_id", "default")
    danh_sach_tu = _tai_va_chuan_hoa_du_lieu()
    trang_thai = _doc_trang_thai_nguoi_dung(user_id)
    trang_thai = _chuan_hoa_trang_thai(trang_thai, danh_sach_tu)
    _ghi_trang_thai_nguoi_dung(user_id, trang_thai)

    chu_de_dang_chon = trang_thai.get("chu_de_dang_chon", "ALL")
    ds_chu_de = lay_danh_sach_chu_de(danh_sach_tu)
    danh_sach_tu_loc = lay_tu_trong_chu_de(danh_sach_tu, chu_de_dang_chon)
    tu_hien_tai = lay_tu_hien_tai(danh_sach_tu, trang_thai)

    thong_ke = lay_thong_ke(danh_sach_tu, chu_de_dang_chon)
    kha_nang = lay_tinh_kha_nang(danh_sach_tu, chu_de_dang_chon)
    chu_ky = tinh_chu_ky_on_tap(danh_sach_tu, chu_de_dang_chon)
    da_hoc_het_chu_de = kiem_tra_hoan_thanh_chu_de(danh_sach_tu, chu_de_dang_chon)
    bang_xep_hang = lay_bang_xep_hang(danh_sach_tu)

    ngan_hang_dap_an = []
    for t in danh_sach_tu:
        m = (t.get("meaning") or "").strip()
        if m and m not in ngan_hang_dap_an:
            ngan_hang_dap_an.append(m)

    bg_image = trang_thai.get("anh_nen") or ANH_NEN_MAC_DINH

    resp = make_response(
        render_template_string(
            GIAO_DIEN,
            user_id=user_id,
            danh_sach_tu=danh_sach_tu,
            danh_sach_tu_loc=danh_sach_tu_loc,
            ds_chu_de=ds_chu_de,
            chu_de_dang_chon=chu_de_dang_chon,
            tu_hien_tai=tu_hien_tai,
            trang_thai=trang_thai,
            thong_ke=thong_ke,
            kha_nang=kha_nang,
            chu_ky=chu_ky,
            da_hoc_het_chu_de=da_hoc_het_chu_de,
            bang_xep_hang=bang_xep_hang,
            ngan_hang_dap_an=ngan_hang_dap_an,
            bg_image=bg_image,
        )
    )
    if not request.cookies.get("vocab_user_id"):
        resp.set_cookie("vocab_user_id", user_id, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


@app.route("/thoat-gon", methods=["GET", "POST"])
def thoat_gon():
    user_id = request.cookies.get("vocab_user_id", "default")
    trang_thai = _doc_trang_thai_nguoi_dung(user_id)
    trang_thai["che_do_gon"] = False
    _ghi_trang_thai_nguoi_dung(user_id, trang_thai)
    return redirect("/")


@app.route("/chon-chu-de", methods=["POST"])
def chon_chu_de():
    user_id = request.cookies.get("vocab_user_id", "default")
    danh_sach_tu = _tai_va_chuan_hoa_du_lieu()
    trang_thai = _doc_trang_thai_nguoi_dung(user_id)

    chu_de = (request.form.get("chu_de") or "ALL").strip()
    ds_chu_de = lay_danh_sach_chu_de(danh_sach_tu)
    if chu_de != "ALL" and chu_de not in ds_chu_de:
        chu_de = "ALL"

    trang_thai["chu_de_dang_chon"] = chu_de
    tu_moi_loc = lay_tu_trong_chu_de(danh_sach_tu, chu_de)
    trang_thai["tu_hien_tai_id"] = tu_moi_loc[0]["id"] if tu_moi_loc else None

    _ghi_trang_thai_nguoi_dung(user_id, trang_thai)
    return redirect("/")


@app.route("/thao-tac", methods=["POST"])
def thao_tac():
    user_id = request.cookies.get("vocab_user_id", "default")
    danh_sach_tu = _tai_va_chuan_hoa_du_lieu()
    trang_thai = _doc_trang_thai_nguoi_dung(user_id)

    ket_qua = (request.form.get("ket_qua") or "").strip()
    chu_de_dang_chon = (request.form.get("chu_de") or trang_thai.get("chu_de_dang_chon") or "ALL").strip()
    try:
        word_id = int(request.form.get("word_id"))
    except (TypeError, ValueError):
        word_id = trang_thai.get("tu_hien_tai_id")

    da_nho = ket_qua == "da_nho"
    if word_id is not None:
        trang_thai["tu_hien_tai_id"] = word_id
    trang_thai["chu_de_dang_chon"] = chu_de_dang_chon

    cap_nhat_sau_thao_tac(danh_sach_tu, trang_thai, da_nho)

    if not da_nho and word_id is not None and lay_tu_theo_id(danh_sach_tu, word_id) is not None:
        trang_thai["tu_hien_tai_id"] = word_id

    trang_thai["chu_de_dang_chon"] = chu_de_dang_chon
    luu_du_lieu(DUONG_DAN_DU_LIEU, danh_sach_tu)
    _ghi_trang_thai_nguoi_dung(user_id, trang_thai)
    return redirect("/")


@app.route("/them-tu", methods=["POST"])
def them_tu():
    user_id = request.cookies.get("vocab_user_id", "default")
    danh_sach_tu = _tai_va_chuan_hoa_du_lieu()
    trang_thai = _doc_trang_thai_nguoi_dung(user_id)

    word = _lam_sach_tu_chuoi(request.form.get("word", ""))
    meaning = _lam_sach_nghia_chuoi(request.form.get("meaning", ""))
    topic = (request.form.get("topic") or "").strip() or "General"
    example = _lam_sach_vi_du_chuoi(request.form.get("example", ""))
    example_vi = _lam_sach_nghia_chuoi(request.form.get("example_vi", ""))

    if word and meaning:
        tu_moi = tao_tu_moi(
            danh_sach_tu,
            word=word,
            meaning=meaning,
            topic=topic,
            example=example,
            example_vi=example_vi,
        )
        if isinstance(tu_moi, dict) and "id" in tu_moi:
            danh_sach_tu = _chuan_hoa_du_lieu_tu(danh_sach_tu)
            luu_du_lieu(DUONG_DAN_DU_LIEU, danh_sach_tu)
            if not trang_thai.get("che_do_gon"):
                trang_thai["chu_de_dang_chon"] = topic
                trang_thai["tu_hien_tai_id"] = tu_moi["id"]
            _ghi_trang_thai_nguoi_dung(user_id, trang_thai)

    return redirect("/")


@app.route("/dat-lai-chu-de", methods=["POST"])
def route_dat_lai_chu_de():
    user_id = request.cookies.get("vocab_user_id", "default")
    danh_sach_tu = _tai_va_chuan_hoa_du_lieu()
    trang_thai = _doc_trang_thai_nguoi_dung(user_id)
    chu_de = (request.form.get("chu_de") or trang_thai.get("chu_de_dang_chon") or "ALL").strip()

    dat_lai_chu_de(danh_sach_tu, trang_thai, chu_de)
    luu_du_lieu(DUONG_DAN_DU_LIEU, danh_sach_tu)
    _ghi_trang_thai_nguoi_dung(user_id, trang_thai)
    return redirect("/")


@app.route("/doi-che-do-gon", methods=["POST"])
def doi_che_do_gon():
    user_id = request.cookies.get("vocab_user_id", "default")
    trang_thai = _doc_trang_thai_nguoi_dung(user_id)
    trang_thai["che_do_gon"] = not bool(trang_thai.get("che_do_gon"))
    _ghi_trang_thai_nguoi_dung(user_id, trang_thai)
    return redirect("/")


@app.route("/doi-anh-nen", methods=["POST"])
def doi_anh_nen():
    user_id = request.cookies.get("vocab_user_id", "default")
    trang_thai = _doc_trang_thai_nguoi_dung(user_id)

    file_anh = request.files.get("bg_file")
    if _kiem_tra_file_anh_hop_le(file_anh):
        ten_goc = secure_filename(file_anh.filename)
        ext = ten_goc.rsplit(".", 1)[1].lower()
        ma_user = "".join(c for c in user_id if c.isalnum()) or "default"
        ma_hash = hashlib.md5(f"{ma_user}_{os.urandom(8).hex()}".encode("utf-8")).hexdigest()[:10]
        ten_luu = f"bg_{ma_user}_{ma_hash}.{ext}"
        duong_dan_luu = os.path.join(THU_MUC_UPLOAD, ten_luu)
        try:
            file_anh.save(duong_dan_luu)
            _xoa_file_anh_cu(trang_thai.get("anh_nen", ""))
            trang_thai["anh_nen"] = f"/static/uploads/{ten_luu}"
            _ghi_trang_thai_nguoi_dung(user_id, trang_thai)
        except Exception as err:
            print("Loi luu anh nen:", err)

    return redirect("/")


@app.route("/reset-anh-nen", methods=["POST"])
def reset_anh_nen():
    user_id = request.cookies.get("vocab_user_id", "default")
    trang_thai = _doc_trang_thai_nguoi_dung(user_id)
    _xoa_file_anh_cu(trang_thai.get("anh_nen", ""))
    trang_thai["anh_nen"] = ANH_NEN_MAC_DINH
    _ghi_trang_thai_nguoi_dung(user_id, trang_thai)
    return redirect("/")


@app.route("/doi-nguoi-dung", methods=["POST"])
def doi_nguoi_dung():
    nhap_user = (request.form.get("user_id") or "").strip()
    ma_sach = "".join(c for c in nhap_user if c.isalnum() or c in ("_", "-")).strip("_-")
    if not ma_sach:
        ma_sach = "default"
    ma_sach = ma_sach[:32]

    danh_sach_tu = _tai_va_chuan_hoa_du_lieu()
    trang_thai = _doc_trang_thai_nguoi_dung(ma_sach)
    trang_thai = _chuan_hoa_trang_thai(trang_thai, danh_sach_tu)
    _ghi_trang_thai_nguoi_dung(ma_sach, trang_thai)

    resp = make_response(redirect("/"))
    resp.set_cookie("vocab_user_id", ma_sach, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


@app.route("/api/tts", methods=["POST"])
def api_tts():
    data = request.get_json(silent=True) or {}
    text = (data.get("text") or "").strip()
    lang = (data.get("lang") or "en").strip().lower()
    if not text:
        return jsonify({"ok": False, "error": "Thiếu nội dung phát âm"}), 400
    url = _lay_hoac_tao_mp3(text, lang=lang)
    if not url:
        return jsonify({"ok": False, "error": "Không tạo được âm thanh"}), 500
    return jsonify({"ok": True, "url": url})


@app.route("/manifest.json")
def manifest():
    data = {
        "name": "Học Từ Vựng Theo Chủ Đề",
        "short_name": "Vocab Study",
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
