import base64
import json
import os
import re
import threading
import time
from datetime import datetime
from uuid import uuid4
from flask import Flask, Response, jsonify, make_response, redirect, render_template_string, request, url_for
from model import (
    cap_nhat_sau_thao_tac,
    chuan_hoa_trang_thai,
    doc_json,
    ghi_json,
    lay_tu_hien_tai,
    thoi_diem_hien_tai,
    tinh_kha_nang_nho,
)

app = Flask(__name__)

THU_MUC_DU_LIEU = os.environ.get("DATA_DIR", ".")
os.makedirs(THU_MUC_DU_LIEU, exist_ok=True)

THU_MUC_NGUOI_DUNG = os.path.join(THU_MUC_DU_LIEU, "users")
os.makedirs(THU_MUC_NGUOI_DUNG, exist_ok=True)

TEP_TU_VUNG = os.path.join(THU_MUC_DU_LIEU, "words_travel.json")
TEP_VAPID = os.path.join(THU_MUC_DU_LIEU, "vapid_keys.json")
THU_MUC_ANH = os.path.join("static", "uploads")
os.makedirs(THU_MUC_ANH, exist_ok=True)

TEN_COOKIE_USER = "vocab_user_id"
VAPID_CLAIMS_SUB = os.environ.get("VAPID_CLAIMS_SUB", "mailto:admin@example.com").strip()

_KHOA_NEN = threading.Lock()
_KHOA_VAPID = threading.Lock()
_DA_KHOI_DONG_NEN = False


def _b64url_no_pad(raw_bytes):
    return base64.urlsafe_b64encode(raw_bytes).decode("utf-8").rstrip("=")


def _tai_hoac_tao_vapid_keys():
    env_pub = os.environ.get("VAPID_PUBLIC_KEY", "").strip()
    env_priv = os.environ.get("VAPID_PRIVATE_KEY", "").strip()
    if env_pub and env_priv:
        return env_pub, env_priv

    with _KHOA_VAPID:
        saved = doc_json(TEP_VAPID, {})
        if isinstance(saved, dict) and saved.get("public_key") and saved.get("private_key"):
            return saved["public_key"].strip(), saved["private_key"].strip()

        try:
            from cryptography.hazmat.primitives import serialization
            from cryptography.hazmat.primitives.asymmetric import ec

            private_key = ec.generate_private_key(ec.SECP256R1())
            priv_der = private_key.private_bytes(
                encoding=serialization.Encoding.DER,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption(),
            )
            pub_raw = private_key.public_key().public_bytes(
                encoding=serialization.Encoding.X962,
                format=serialization.PublicFormat.UncompressedPoint,
            )
            pub_b64 = _b64url_no_pad(pub_raw)
            priv_b64 = _b64url_no_pad(priv_der)
            ghi_json(TEP_VAPID, {"public_key": pub_b64, "private_key": priv_b64})
            return pub_b64, priv_b64
        except Exception as err:
            print(f"[CANH BAO TAO VAPID] {err}")
            return "", ""


VAPID_PUBLIC_KEY, VAPID_PRIVATE_KEY = _tai_hoac_tao_vapid_keys()


SERVICE_WORKER_JS = """
self.addEventListener("push", function(event) {
  let payload = {
    title: "Nhắc học từ vựng du lịch",
    body: "Đã đến giờ học — vào ôn vài từ vựng nhé!"
  };
  if (event.data) {
    try {
      const parsed = event.data.json();
      payload.title = parsed.title || payload.title;
      payload.body = parsed.body || payload.body;
    } catch (e) {
      payload.body = event.data.text() || payload.body;
    }
  }
  event.waitUntil(
    self.registration.showNotification(payload.title, {
      body: payload.body,
      vibrate: [200, 100, 200],
      tag: "vocab-study-reminder",
      renotify: true
    })
  );
});

self.addEventListener("notificationclick", function(event) {
  event.notification.close();
  event.waitUntil(
    clients.matchAll({ type: "window", includeUncontrolled: true }).then(function(clientList) {
      for (let i = 0; i < clientList.length; i++) {
        const client = clientList[i];
        if ("focus" in client) return client.focus();
      }
      if (clients.openWindow) {
        return clients.openWindow("/");
      }
    })
  );
});
"""


GIAO_DIEN = """
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="apple-mobile-web-app-capable" content="yes" />
  <meta name="mobile-web-app-capable" content="yes" />
  <link rel="manifest" href="{{ url_for('manifest_json') }}" />
  <title>Học Từ Vựng Du Lịch</title>
  <style>
- { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif; }
    body {
      margin: 0;
      min-height: 100vh;
      background: #0f172a;
      color: #f8fafc;
      display: flex;
      justify-content: center;
      padding: 10px 12px;
      {% if hinh_nen %}
      background-image: linear-gradient(rgba(15, 23, 42, 0.72), rgba(15, 23, 42, 0.85)), url("{{ hinh_nen }}");
      background-size: cover;
      background-position: center;
      background-attachment: fixed;
      {% endif %}
    }
    .khung-dien-thoai {
      width: 100%;
      max-width: 440px;
      background: rgba(30, 41, 59, 0.94);
      backdrop-filter: blur(10px);
      border: 1px solid rgba(148, 163, 184, 0.25);
      border-radius: 22px;
      padding: 14px;
      box-shadow: 0 18px 40px rgba(0, 0, 0, 0.45);
      align-self: flex-start;
    }
    .dau-trang {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 12px;
      color: #cbd5e1;
      margin-bottom: 10px;
      gap: 8px;
    }
    .nhan-chu-de {
      background: rgba(59, 130, 246, 0.25);
      border: 1px solid rgba(96, 165, 250, 0.45);
      color: #bfdbfe;
      padding: 5px 11px;
      border-radius: 999px;
      font-weight: 700;
    }
    .thanh-chu-de {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-bottom: 10px;
    }
    .nut-chu-de {
      border: 1px solid rgba(148, 163, 184, 0.3);
      background: rgba(15, 23, 42, 0.75);
      color: #e2e8f0;
      border-radius: 999px;
      padding: 6px 11px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
    }
    .nut-chu-de.dang-chon {
      background: #2563eb;
      border-color: #60a5fa;
      color: #ffffff;
    }
    .hop-nhac-hoc {
      background: rgba(37, 99, 235, 0.16);
      border: 1px solid rgba(96, 165, 250, 0.4);
      border-radius: 14px;
      padding: 10px 12px;
      margin-bottom: 10px;
      font-size: 12px;
      line-height: 1.45;
    }
    .hop-nhac-hoc.den-gio {
      background: rgba(217, 119, 6, 0.25);
      border-color: #fbbf24;
      color: #fef3c7;
    }
    .the-tu {
      background: rgba(15, 23, 42, 0.88);
      border: 1px solid rgba(148, 163, 184, 0.28);
      border-radius: 20px;
      padding: 20px 16px;
      text-align: center;
      margin-bottom: 10px;
      cursor: pointer;
      {% if hinh_nen %}
      background-image: linear-gradient(rgba(15, 23, 42, 0.78), rgba(15, 23, 42, 0.88)), url("{{ hinh_nen }}");
      background-size: cover;
      background-position: center;
      {% endif %}
    }
    .tu-tieng-anh {
      font-size: 30px;
      font-weight: 800;
      color: #ffffff;
      margin-bottom: 6px;
      line-height: 1.2;
    }
    .phien-am {
      font-size: 14px;
      color: #fcd34d;
      margin-bottom: 8px;
    }
    .nghia-tu {
      font-size: 20px;
      font-weight: 700;
      color: #6ee7b7;
      margin-top: 6px;
    }
    .hop-nghia {
      display: block;
      margin-top: 10px;
      padding-top: 10px;
      border-top: 1px dashed rgba(148, 163, 184, 0.3);
      text-align: left;
    }
    .vi-du {
      font-size: 13px;
      color: #e2e8f0;
      margin-top: 4px;
      line-height: 1.45;
    }
    .hang-nut-phu {
      display: flex;
      flex-wrap: wrap;
      justify-content: center;
      gap: 8px;
      margin-bottom: 10px;
    }
    .nut-phu {
      background: rgba(51, 65, 85, 0.92);
      color: #f8fafc;
      border: 1px solid rgba(148, 163, 184, 0.25);
      border-radius: 12px;
      padding: 9px 12px;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
      text-decoration: none;
    }
    .nhom-nut-chinh {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
      margin-bottom: 10px;
    }
    .nut-hoc-tiep {
      background: #d97706;
      color: #ffffff;
      border: none;
      border-radius: 14px;
      padding: 14px 10px;
      font-size: 14px;
      font-weight: 700;
      cursor: pointer;
    }
    .nut-da-nho {
      background: #059669;
      color: #ffffff;
      border: none;
      border-radius: 14px;
      padding: 14px 10px;
      font-size: 14px;
      font-weight: 700;
      cursor: pointer;
    }
    .hop-tuy-chinh {
      background: rgba(15, 23, 42, 0.78);
      border: 1px solid rgba(148, 163, 184, 0.2);
      border-radius: 16px;
      padding: 11px 12px;
      margin-top: 8px;
      font-size: 13px;
    }
    .hop-tuy-chinh summary {
      cursor: pointer;
      font-weight: 700;
      color: #93c5fd;
    }
    .truong-nhap {
      width: 100%;
      margin-top: 8px;
      padding: 9px 10px;
      border-radius: 10px;
      border: 1px solid #475569;
      background: #1e293b;
      color: #f8fafc;
      font-size: 13px;
    }
    .nut-luu {
      width: 100%;
      margin-top: 9px;
      padding: 10px;
      border-radius: 11px;
      border: none;
      background: #2563eb;
      color: #ffffff;
      font-weight: 700;
      font-size: 13px;
      cursor: pointer;
    }
    .lua-chon-test {
      width: 100%;
      text-align: left;
      padding: 10px 12px;
      margin-top: 8px;
      border-radius: 11px;
      border: 1px solid rgba(148, 163, 184, 0.3);
      background: #1e293b;
      color: #f8fafc;
      font-size: 13px;
      cursor: pointer;
    }
    .lua-chon-test.dung {
      background: rgba(5, 150, 105, 0.35);
      border-color: #34d399;
      color: #d1fae5;
      font-weight: 700;
    }
    .lua-chon-test.sai {
      background: rgba(220, 38, 38, 0.35);
      border-color: #f87171;
      color: #fee2e2;
    }
    .hop-dap-an-test {
      margin-top: 10px;
      padding: 10px 12px;
      border-radius: 12px;
      background: rgba(30, 41, 59, 0.92);
      border: 1px solid rgba(96, 165, 250, 0.35);
      font-size: 13px;
      line-height: 1.5;
    }
    .hang-nut-test {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: 10px;
    }
    .danh-sach-da-on {
      margin-top: 8px;
      max-height: 150px;
      overflow-y: auto;
      font-size: 12px;
      color: #cbd5e1;
      line-height: 1.5;
    }
    .thong-bao {
      background: rgba(16, 185, 129, 0.2);
      border: 1px solid rgba(52, 211, 153, 0.45);
      color: #a7f3d0;
      padding: 8px 10px;
      border-radius: 10px;
      font-size: 12px;
      margin-bottom: 10px;
    }
    .che-do-1-tu .hop-nghia,
    .che-do-1-tu .hop-tuy-chinh {
      display: none;
    }
    .che-do-1-tu .the-tu {
      padding: 18px 14px;
      margin-bottom: 10px;
    }
    .che-do-1-tu .nhom-nut-chinh {
      display: grid;
      margin-bottom: 2px;
    }
  </style>
</head>
<body>
  <div class="khung-dien-thoai {% if che_do_1_tu %}che-do-1-tu{% endif %}">
    <div class="dau-trang">
      <span class="nhan-chu-de">{{ tu.chu_de }}</span>
      <span>Đã nhớ: {{ so_da_nho }}/{{ tong_tu }} từ</span>
    </div>

    <form method="post" action="{{ url_for('chon_chu_de') }}" class="thanh-chu-de">
      {% for cd in danh_sach_chu_de %}
        <button
          type="submit"
          name="chu_de"
          value="{{ cd }}"
          class="nut-chu-de {% if cd|trim|lower == chu_de_dang_chon|trim|lower %}dang-chon{% endif %}"
        >{{ cd }}</button>
      {% endfor %}
    </form>

    <div id="bannerNhacHoc" class="hop-nhac-hoc">
      <div style="font-weight:700; color:#93c5fd;">
        Nhắc học tự động: <span id="gioNhacHienThi">{{ gio_nhac_hoc }}</span>
        {% if tu_dong_gio_ranh %}<span style="color:#6ee7b7;">(Tự nhận giờ rảnh)</span>{% endif %}
      </div>
      <div id="loiNhacHienThi" style="margin-top:2px;">{{ loi_nhac_hoc }}</div>
      <div id="trangThaiPushHienThi" style="color:#94a3b8; font-size:11px; margin-top:4px;">
        Đang kiểm tra trạng thái thông báo nền...
      </div>
      <div style="margin-top:6px; display:flex; gap:6px; flex-wrap:wrap;">
        <button type="button" class="nut-phu" style="padding:5px 9px; font-size:11px;" onclick="batThongBaoTrinhDuyet()">Bật thông báo nền</button>
        <button type="button" class="nut-phu" style="padding:5px 9px; font-size:11px;" onclick="nhacNgayBayGio()">Nhắc thử ngay</button>
      </div>
    </div>

    {% if thong_bao %}
    <div class="thong-bao">{{ thong_bao }}</div>
    {% endif %}

    <div class="the-tu" onclick="chamThePhatAm()">
      <div class="tu-tieng-anh" id="tuAnh">{{ tu.tu }}</div>
      <div class="phien-am">{{ tu.phien_am }}</div>
      <div class="nghia-tu">{{ tu.nghia }}</div>

      <div class="hop-nghia">
        <div class="vi-du">Ví dụ: "{{ tu.vi_du }}"</div>
      </div>
    </div>

    <div class="hang-nut-phu">
      <button type="button" class="nut-phu" onclick="docTu(document.getElementById('tuAnh').innerText)">Phát âm</button>
      <form method="post" action="{{ url_for('doi_che_do_1_tu') }}" style="display:inline;">
        <button type="submit" class="nut-phu">
          {% if che_do_1_tu %}Mở đầy đủ{% else %}Gọn 1 từ (Màn hình chính){% endif %}
        </button>
      </form>
    </div>

    <form method="post" action="{{ url_for('thao_tac') }}" class="nhom-nut-chinh">
      <button type="submit" name="ket_qua" value="chua_nho" class="nut-hoc-tiep">Chưa nhớ (Học tiếp)</button>
      <button type="submit" name="ket_qua" value="da_nho" class="nut-da-nho">Đã nhớ (Từ mới)</button>
    </form>

    <details class="hop-tuy-chinh">
      <summary>Cài đặt thời gian rảnh & nhắc học</summary>
      <form method="post" action="{{ url_for('cai_dat_nhac_hoc') }}">
        <label style="display:block; margin-top:8px; font-size:12px; color:#cbd5e1;">
          Giờ rảnh / giờ nhắc học mỗi ngày (HH:MM):
        </label>
        <input class="truong-nhap" type="time" name="gio_nhac_hoc" value="{{ gio_nhac_hoc }}" required />

        <label style="display:block; margin-top:8px; font-size:12px; color:#cbd5e1;">
          Lời nhắc của app/web:
        </label>
        <input class="truong-nhap" type="text" name="loi_nhac_hoc" value="{{ loi_nhac_hoc }}" placeholder="Đã đến giờ rảnh, vào ôn từ vựng du lịch nhé!" />

        <label style="display:flex; align-items:center; gap:8px; margin-top:8px; font-size:12px; color:#e2e8f0;">
          <input type="checkbox" name="tu_dong_gio_ranh" value="1" {% if tu_dong_gio_ranh %}checked{% endif %} />
          Tự động cập nhật giờ rảnh theo thời điểm bạn hay vào học
        </label>

        <label style="display:flex; align-items:center; gap:8px; margin-top:6px; font-size:12px; color:#e2e8f0;">
          <input type="checkbox" name="bat_nhac_hoc" value="1" {% if bat_nhac_hoc %}checked{% endif %} />
          Bật chế độ app/web nhắc học tự động
        </label>

        <button type="submit" class="nut-luu">Lưu lịch nhắc học</button>
      </form>
      {% if lich_su_gio_ranh %}
      <div style="margin-top:8px; font-size:11px; color:#94a3b8;">
        Khung giờ bạn hay học gần đây: {{ lich_su_gio_ranh | join(", ") }}
      </div>
      {% endif %}
    </details>

    <details class="hop-tuy-chinh">
      <summary>Ghim ra màn hình chính điện thoại</summary>
      <div style="margin-top:8px; font-size:12px; color:#cbd5e1; line-height:1.5;">
        <div>• <strong>iPhone (Safari):</strong> bấm biểu tượng <em>Chia sẻ</em> → chọn <em>Thêm vào MH chính</em>, sau đó mở app từ màn hình chính để nhận thông báo khi tắt màn hình.</div>
        <div>• <strong>Android (Chrome / Cốc Cốc):</strong> bấm dấu <em>⋮</em> → chọn <em>Thêm vào màn hình chính</em>.</div>
        <div style="margin-top:4px; color:#93c5fd;">Tip: Bật <em>Gọn 1 từ (Màn hình chính)</em> ở trên để mở màn hình chính chỉ tập trung đúng 1 từ.</div>
      </div>
    </details>

    <details class="hop-tuy-chinh">
      <summary>Từ đã ôn / đã nhớ ({{ so_da_nho }}/{{ tong_tu }})</summary>
      <div class="danh-sach-da-on">
        {% if danh_sach_da_nho %}
          {% for item in danh_sach_da_nho %}
            <div>• <strong>{{ item.tu }}</strong> [{{ item.chu_de }}]: {{ item.nghia }} (đã ôn: {{ item.so_lan_on or 0 }})</div>
          {% endfor %}
        {% else %}
          <div>Chưa có từ nào được đánh dấu đã nhớ.</div>
        {% endif %}
      </div>
    </details>

    <details class="hop-tuy-chinh">
      <summary>Thêm từ vựng mới</summary>
      <form method="post" action="{{ url_for('them_tu_moi') }}">
        <input class="truong-nhap" type="text" name="tu" placeholder="Từ tiếng Anh (vd: boarding pass)" required />
        <input class="truong-nhap" type="text" name="nghia" placeholder="Nghĩa tiếng Việt (vd: thẻ lên máy bay)" required />
        <input class="truong-nhap" type="text" name="chu_de" list="goiYChuDe" placeholder="Chủ đề (vd: Thủ tục, Máy bay, Mua sắm)" />
        <datalist id="goiYChuDe">
          {% for cd in danh_sach_chu_de %}
            {% if cd != "Tất cả" %}
              <option value="{{ cd }}"></option>
            {% endif %}
          {% endfor %}
        </datalist>
        <input class="truong-nhap" type="text" name="phien_am" placeholder="Phiên âm IPA (không bắt buộc)" />
        <input class="truong-nhap" type="text" name="vi_du" placeholder="Câu ví dụ tiếng Anh (không bắt buộc)" />
        <button type="submit" class="nut-luu">Lưu từ vựng mới</button>
      </form>
    </details>

    <details class="hop-tuy-chinh" id="khoiBaiTest">
      <summary>Bài test "{{ chu_de_dang_chon }}" ({{ so_cau_test }} từ)</summary>
      <div style="margin-top:8px;">
        <div id="tieuDeTest" style="font-weight:700; color:#a5b4fc; font-size:13px;">
          Kiểm tra {{ so_cau_test }} từ trong "{{ chu_de_dang_chon }}"
        </div>
        <div id="noiDungCauHoi" style="margin-top:8px;">
          <button type="button" class="nut-luu" onclick="batDauTest()">Bắt đầu bài test ({{ so_cau_test }} câu)</button>
        </div>
      </div>
    </details>

    <details class="hop-tuy-chinh">
      <summary>Đặt hình nền theo ý bạn</summary>
      <form method="post" action="{{ url_for('doi_anh_nen') }}" enctype="multipart/form-data">
        <input class="truong-nhap" type="file" name="file_anh" accept="image/*" required />
        <button type="submit" class="nut-luu">Tải ảnh nền lên</button>
      </form>
      {% if hinh_nen %}
      <form method="post" action="{{ url_for('xoa_anh_nen') }}">
        <button type="submit" class="nut-phu" style="width:100%; margin-top:6px;">Về ảnh nền mặc định</button>
      </form>
      {% endif %}
    </details>
  </div>

  <script>
    const DU_LIEU_TEST_CHU_DE = {{ danh_sach_test_json | safe }};
    const GIO_NHAC_HOC = {{ gio_nhac_hoc | tojson }};
    const LOI_NHAC_HOC = {{ loi_nhac_hoc | tojson }};
    const BAT_NHAC_HOC = {{ 'true' if bat_nhac_hoc else 'false' }};
    const TU_HIEU_UNG = {{ tu.tu | tojson }};
    const VAPID_PUBLIC_KEY = {{ vapid_public_key | tojson }};

    let cauHoiTest = [];
    let chiSoCau = 0;
    let soCauDung = 0;
    let swRegistration = null;

    function capNhatDongTrangThaiPush(text) {
      const el = document.getElementById("trangThaiPushHienThi");
      if (el) el.innerText = text;
    }

    function urlBase64ToUint8Array(base64String) {
      const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
      const base64 = (base64String + padding).replace(/-/g, "+").replace(/_/g, "/");
      const rawData = window.atob(base64);
      const outputArray = new Uint8Array(rawData.length);
      for (let i = 0; i < rawData.length; ++i) {
        outputArray[i] = rawData.charCodeAt(i);
      }
      return outputArray;
    }

    async function dangKyServiceWorkerVaPush() {
      if (!("serviceWorker" in navigator)) {
        capNhatDongTrangThaiPush("Trình duyệt không hỗ trợ Service Worker đẩy nền.");
        return false;
      }
      try {
        swRegistration = await navigator.serviceWorker.register("/sw.js", { scope: "/" });
        await navigator.serviceWorker.ready;
        if (!("PushManager" in window)) {
          capNhatDongTrangThaiPush("Trình duyệt chưa hỗ trợ PushManager nền.");
          return false;
        }
        if (Notification.permission !== "granted") {
          capNhatDongTrangThaiPush("Chưa cấp quyền thông báo — bấm 'Bật thông báo nền'.");
          return false;
        }
        if (!VAPID_PUBLIC_KEY) {
          capNhatDongTrangThaiPush("Thiếu VAPID public key trên server.");
          return false;
        }

        let sub = await swRegistration.pushManager.getSubscription();
        if (!sub) {
          sub = await swRegistration.pushManager.subscribe({
            userVisibleOnly: true,
            applicationServerKey: urlBase64ToUint8Array(VAPID_PUBLIC_KEY)
          });
        }
        const res = await fetch("/dang-ky-push", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ subscription: sub })
        });
        const data = await res.json();
        if (data && data.ok) {
          capNhatDongTrangThaiPush("Đã đăng ký đẩy nền với server (không cần mở app tới giờ).");
          return true;
        }
        capNhatDongTrangThaiPush("Đăng ký push chưa thành công — thử bấm 'Bật thông báo nền' lại.");
        return false;
      } catch (e) {
        capNhatDongTrangThaiPush("Lỗi đăng ký push nền (nếu dùng iPhone hãy mở từ Màn hình chính).");
        return false;
      }
    }

    function lamSachTuDeDoc(chu) {
      if (!chu) return "";
      return String(chu)
        .replace(/#\d+/g, "")
        .replace(/\([^)]*\)/g, "")
        .replace(/\s+/g, " ")
        .trim();
    }

    function lamSachViDuDeDoc(chu) {
      if (!chu) return "";
      return String(chu)
        .replace(/\(Practice card\s*#?\d+\)/gi, "")
        .replace(/#\d+/g, "")
        .replace(/\s+/g, " ")
        .trim();
    }

    function phatAmNoiDung(chu) {
      if (!chu || !("speechSynthesis" in window)) return;
      try {
        window.speechSynthesis.cancel();
        const loiNoi = new SpeechSynthesisUtterance(chu);
        loiNoi.lang = "en-US";
        window.speechSynthesis.speak(loiNoi);
      } catch (e) {}
    }

    function docTu(chu) {
      phatAmNoiDung(lamSachTuDeDoc(chu));
    }

    function docViDu(chu) {
      phatAmNoiDung(lamSachViDuDeDoc(chu));
    }

    function chamThePhatAm() {
      const el = document.getElementById("tuAnh");
      if (el) docTu(el.innerText);
    }

    function tronMang(arr) {
      const copy = arr.slice();
      for (let i = copy.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [copy[i], copy[j]] = [copy[j], copy[i]];
      }
      return copy;
    }

    function batDauTest() {
      if (!Array.isArray(DU_LIEU_TEST_CHU_DE) || DU_LIEU_TEST_CHU_DE.length === 0) return;
      const khoi = document.getElementById("khoiBaiTest");
      if (khoi) khoi.open = true;

      const dsCauHoi = tronMang(DU_LIEU_TEST_CHU_DE).slice(0, 1000);
      const nganHangDapAn = DU_LIEU_TEST_CHU_DE.map((x) => x.nghia).filter(Boolean);

      cauHoiTest = dsCauHoi.map((item) => {
        const dapAnDung = item.nghia || "";
        const nhieu = tronMang(
          DU_LIEU_TEST_CHU_DE.filter((x) => x.id !== item.id && x.nghia)
        )
          .slice(0, 3)
          .map((x) => x.nghia);

        if (nhieu.length < 3) {
          for (const g of tronMang(nganHangDapAn)) {
            if (nhieu.length >= 3) break;
            if (g !== dapAnDung && !nhieu.includes(g)) nhieu.push(g);
          }
        }

        const luaChon = tronMang([dapAnDung, ...nhieu]);
        return {
          tu: lamSachTuDeDoc(item.tu || ""),
          phien_am: item.phien_am || "",
          vi_du: lamSachViDuDeDoc(item.vi_du || ""),
          dapAnDung,
          luaChon,
        };
      });
      chiSoCau = 0;
      soCauDung = 0;
      hienThiCauHoi();
    }

    function hienThiCauHoi() {
      const box = document.getElementById("noiDungCauHoi");
      const tieuDe = document.getElementById("tieuDeTest");
      if (!box || !tieuDe) return;

      if (chiSoCau >= cauHoiTest.length) {
        const tyLe = Math.round((soCauDung / cauHoiTest.length) * 100);
        tieuDe.innerText = "Kết quả bài test";
        box.innerHTML = `
          <div style="font-size:15px; font-weight:700; color:#6ee7b7; margin-top:4px;">
            Đúng ${soCauDung}/${cauHoiTest.length} câu (${tyLe}%)
          </div>
          <div style="font-size:12px; color:#cbd5e1; margin-top:4px;">
            ${tyLe >= 80 ? "Bạn nhớ rất chắc phần từ vựng này!" : "Khá tốt, hãy ôn thêm các từ chưa chắc rồi làm lại nhé."}
          </div>
          <button type="button" class="nut-luu" onclick="batDauTest()">Làm lại bài test</button>
        `;
        return;
      }

      const q = cauHoiTest[chiSoCau];
      tieuDe.innerText = `Câu ${chiSoCau + 1}/${cauHoiTest.length}`;
      const buttonsHtml = q.luaChon
        .map(
          (opt, idx) =>
            `<button type="button" class="lua-chon-test" data-opt-idx="${idx}" onclick="chonDapAn(${idx})">${opt}</button>`
        )
        .join("");

      box.innerHTML = `
        <div style="font-size:20px; font-weight:800; color:#ffffff;">${q.tu}</div>
        <div style="font-size:13px; color:#fcd34d;">${q.phien_am}</div>
        <div style="font-size:12px; color:#cbd5e1; margin-top:6px;">Chọn nghĩa tiếng Việt đúng:</div>
        <div id="danhSachLuaChonTest">${buttonsHtml}</div>
        <div id="phanHoiTest"></div>
      `;
    }

    function chonDapAn(optIdx) {
      const q = cauHoiTest[chiSoCau];
      if (!q) return;
      const chon = q.luaChon[optIdx];
      const dung = q.dapAnDung;
      const tatCa = document.querySelectorAll("#danhSachLuaChonTest .lua-chon-test");

      tatCa.forEach((b) => {
        b.disabled = true;
        if (b.innerText === dung) {
          b.classList.add("dung");
        }
      });

      const laDung = chon === dung;
      if (laDung) {
        soCauDung += 1;
      } else if (tatCa[optIdx]) {
        tatCa[optIdx].classList.add("sai");
      }

      const phanHoi = document.getElementById("phanHoiTest");
      if (phanHoi) {
        const nutKeTiepText = chiSoCau + 1 < cauHoiTest.length ? "Câu tiếp theo" : "Xem kết quả";
        const nutNgheViDu = q.vi_du
          ? `<button type="button" class="nut-phu" onclick='docViDu(${JSON.stringify(q.vi_du)})'>Nghe lại ví dụ</button>`
          : "";

        phanHoi.innerHTML = `
          <div class="hop-dap-an-test">
            <div style="font-weight:700; color:${laDung ? "#6ee7b7" : "#fca5a5"};">
              ${laDung ? "Chính xác!" : "Chưa đúng"}
            </div>
            <div style="margin-top:4px;"><strong>Từ:</strong> ${q.tu} ${q.phien_am ? `<span style="color:#fcd34d;">(${q.phien_am})</span>` : ""}</div>
            <div><strong>Đáp án đúng:</strong> <span style="color:#6ee7b7; font-weight:700;">${dung}</span></div>
            ${q.vi_du ? `<div style="color:#cbd5e1; margin-top:4px;">Ví dụ: "${q.vi_du}"</div>` : ""}
            <div class="hang-nut-test">
              <button type="button" class="nut-phu" onclick='docTu(${JSON.stringify(q.tu)})'>Nghe lại từ</button>
              ${nutNgheViDu}
            </div>
            <button type="button" class="nut-luu" onclick="chuyenCauTestTiep()">${nutKeTiepText}</button>
          </div>
        `;
      }
    }

    function chuyenCauTestTiep() {
      chiSoCau += 1;
      hienThiCauHoi();
    }

    async function guiThongBaoHeThong(tieuDe, noiDung) {
      const banner = document.getElementById("bannerNhacHoc");
      const loiEl = document.getElementById("loiNhacHienThi");
      if (banner) banner.classList.add("den-gio");
      if (loiEl) loiEl.innerText = noiDung;

      if ("Notification" in window && Notification.permission === "granted") {
        try {
          if (swRegistration && swRegistration.showNotification) {
            await swRegistration.showNotification(tieuDe, {
              body: noiDung,
              vibrate: [200, 100, 200],
              tag: "vocab-study-reminder",
              renotify: true
            });
          } else {
            new Notification(tieuDe, { body: noiDung });
          }
        } catch (e) {}
      }
    }

    function batThongBaoTrinhDuyet() {
      if (!("Notification" in window)) {
        alert("Trình duyệt này chưa hỗ trợ thông báo.");
        return;
      }
      Notification.requestPermission().then(async (perm) => {
        if (perm === "granted") {
          const ok = await dangKyServiceWorkerVaPush();
          guiThongBaoHeThong(
            "Nhắc học từ vựng",
            ok
              ? `Đã bật thông báo nền! Server sẽ gửi thông báo lúc ${GIO_NHAC_HOC} mà không cần mở app.`
              : `Đã cấp quyền thông báo lúc ${GIO_NHAC_HOC}. (Trên iPhone hãy mở từ Màn hình chính để nhận push nền).`
          );
        } else {
          alert("Bạn chưa cấp quyền thông báo; hãy bật quyền thông báo trong cài đặt trình duyệt/điện thoại.");
        }
      });
    }

    function nhacNgayBayGio() {
      const thongDiep = `${LOI_NHAC_HOC} (Từ hiện tại: ${TU_HIEU_UNG})`;
      guiThongBaoHeThong("Đã đến giờ học từ vựng!", thongDiep);
    }

    dangKyServiceWorkerVaPush();
  </script>
</body>
</html>
"""


def _chuan_hoa_user_id(raw_id):
    if not raw_id:
        return ""
    sach = re.sub(r"[^a-zA-Z0-9_-]", "", str(raw_id).strip())
    return sach[:32]


def _lay_hoac_tao_user_id():
    cookie_id = _chuan_hoa_user_id(request.cookies.get(TEN_COOKIE_USER, ""))
    if cookie_id:
        return cookie_id, False
    return uuid4().hex[:12], True


def _tep_trang_thai_cua_user(user_id):
    return os.path.join(THU_MUC_NGUOI_DUNG, f"state_{user_id}.json")


def _gan_cookie_user(response, user_id):
    response.set_cookie(
        TEN_COOKIE_USER,
        user_id,
        max_age=60 * 60 * 24 * 365,
        httponly=True,
        samesite="Lax",
    )
    return response


def _lam_sach_tu_chuoi(tu):
    if not tu:
        return ""
    sach = re.sub(r"#\d+", "", str(tu))
    sach = re.sub(r"\([^)]*\)", "", sach)
    return re.sub(r"\s+", " ", sach).strip()


def _lam_sach_vi_du_chuoi(vi_du):
    if not vi_du:
        return ""
    sach = re.sub(r"\(Practice card\s*#?\d+\)", "", str(vi_du), flags=re.IGNORECASE)
    sach = re.sub(r"#\d+", "", sach)
    return re.sub(r"\s+", " ", sach).strip()


def _cap_nhat_gio_ranh_tu_dong(trang_thai):
    now = datetime.now()
    gio_hien_tai = now.strftime("%H:00")
    lich_su = trang_thai.get("lich_su_gio_ranh", [])
    if not isinstance(lich_su, list):
        lich_su = []

    lich_su.append(gio_hien_tai)
    lich_su = lich_su[-30:]
    trang_thai["lich_su_gio_ranh"] = lich_su

    dem = {}
    for g in lich_su:
        if isinstance(g, str) and re.match(r"^\d{2}:\d{2}$", g):
            dem[g] = dem.get(g, 0) + 1

    if dem and bool(trang_thai.get("tu_dong_gio_ranh", True)):
        gio_pho_bien = max(dem.items(), key=lambda x: x[1])[0]
        trang_thai["gio_nhac_hoc"] = gio_pho_bien


def _tai_tu_va_trang_thai(user_id):
    danh_sach_tu_goc = doc_json(TEP_TU_VUNG, [])
    if not isinstance(danh_sach_tu_goc, list):
        danh_sach_tu_goc = []

    danh_sach_tu = []
    for item in danh_sach_tu_goc:
        if not isinstance(item, dict):
            continue
        ban_sao = dict(item)
        ban_sao["tu"] = _lam_sach_tu_chuoi(ban_sao.get("tu", ""))
        ban_sao["vi_du"] = _lam_sach_vi_du_chuoi(ban_sao.get("vi_du", ""))
        if ban_sao.get("chu_de") is not None:
            ban_sao["chu_de"] = str(ban_sao.get("chu_de")).strip()
        danh_sach_tu.append(ban_sao)

    valid_ids = [item.get("id") for item in danh_sach_tu if "id" in item]
    valid_set = set(valid_ids)

    tep_state = _tep_trang_thai_cua_user(user_id)
    trang_thai_goc = doc_json(tep_state, {})
    if not isinstance(trang_thai_goc, dict):
        trang_thai_goc = {}

    chu_de_goc = (trang_thai_goc.get("chu_de_dang_chon") or "").strip()

    trang_thai = chuan_hoa_trang_thai(trang_thai_goc)
    if not isinstance(trang_thai, dict):
        trang_thai = {}
    for k, v in trang_thai_goc.items():
        if k not in trang_thai:
            trang_thai[k] = v

    trang_thai["user_id"] = user_id

    if chu_de_goc and not (trang_thai.get("chu_de_dang_chon") or "").strip():
        trang_thai["chu_de_dang_chon"] = chu_de_goc
    elif chu_de_goc and chu_de_goc != "Tất cả" and (trang_thai.get("chu_de_dang_chon") or "").strip() in ("", "Tất cả"):
        trang_thai["chu_de_dang_chon"] = chu_de_goc

    da_nho_ids = []
    for tid in trang_thai.get("da_nho_ids", []):
        if tid in valid_set and tid not in da_nho_ids:
            da_nho_ids.append(tid)
    trang_thai["da_nho_ids"] = da_nho_ids

    so_lan_on_map = trang_thai.get("so_lan_on_theo_tu", {})
    if not isinstance(so_lan_on_map, dict):
        so_lan_on_map = {}
    trang_thai["so_lan_on_theo_tu"] = so_lan_on_map

    if not (trang_thai.get("chu_de_dang_chon") or "").strip():
        trang_thai["chu_de_dang_chon"] = "Tất cả"

    trang_thai["che_do_1_tu"] = bool(trang_thai.get("che_do_1_tu", False))
    trang_thai["tu_dong_gio_ranh"] = bool(trang_thai.get("tu_dong_gio_ranh", True))
    trang_thai["bat_nhac_hoc"] = bool(trang_thai.get("bat_nhac_hoc", True))

    gio_nhac = str(trang_thai.get("gio_nhac_hoc") or "20:00").strip()
    if not re.match(r"^\d{2}:\d{2}$", gio_nhac):
        gio_nhac = "20:00"
    trang_thai["gio_nhac_hoc"] = gio_nhac

    loi_nhac = str(trang_thai.get("loi_nhac_hoc") or "").strip()
    if not loi_nhac:
        loi_nhac = "Đã đến khung giờ rảnh của bạn — vào ôn vài từ vựng du lịch nhé!"
    trang_thai["loi_nhac_hoc"] = loi_nhac

    if not isinstance(trang_thai.get("lich_su_gio_ranh"), list):
        trang_thai["lich_su_gio_ranh"] = []

    return danh_sach_tu, trang_thai


def _lay_danh_sach_chu_de(danh_sach_tu):
    chu_de_co_san = []
    da_co = {"tất cả"}
    for item in danh_sach_tu:
        cd = (item.get("chu_de") or "").strip()
        if cd and cd.lower() not in da_co:
            da_co.add(cd.lower())
            chu_de_co_san.append(cd)
    return ["Tất cả"] + chu_de_co_san


def _chuan_khop_chu_de(chu_de_dang_chon, danh_sach_chu_de):
    cd_chuan = (chu_de_dang_chon or "").strip()
    if not cd_chuan or cd_chuan.lower() == "tất cả":
        return "Tất cả"
    for cd in danh_sach_chu_de:
        if cd.strip().lower() == cd_chuan.lower():
            return cd
    return "Tất cả"


def _loc_tu_theo_chu_de(danh_sach_tu, chu_de_dang_chon):
    cd_chuan = (chu_de_dang_chon or "").strip()
    if not cd_chuan or cd_chuan.lower() == "tất cả":
        return danh_sach_tu[:1000]
    ket_qua = [
        item for item in danh_sach_tu
        if (item.get("chu_de") or "").strip().lower() == cd_chuan.lower()
    ]
    return ket_qua


def _lay_tu_theo_id_hoac_mac_dinh(danh_sach_tu, trang_thai):
    id_hien_tai = trang_thai.get("tu_hien_tai_id")
    if id_hien_tai is not None:
        for item in danh_sach_tu:
            if item.get("id") == id_hien_tai:
                return item
    return danh_sach_tu[0]


def _chuyen_tu_ke_tiep(danh_sach_tu, trang_thai):
    if not danh_sach_tu:
        return
    ids = [item.get("id") for item in danh_sach_tu if "id" in item]
    if not ids:
        return
    hien_tai = trang_thai.get("tu_hien_tai_id")
    if hien_tai in ids:
        idx = (ids.index(hien_tai) + 1) % len(ids)
    else:
        idx = 0
    trang_thai["tu_hien_tai_id"] = ids[idx]


def gui_push_cho_nguoi_dung(trang_thai, title, body):
    sub = trang_thai.get("push_subscription")
    if not sub or not VAPID_PRIVATE_KEY or not VAPID_PUBLIC_KEY:
        return False
    try:
        from pywebpush import webpush

        webpush(
            subscription_info=sub,
            data=json.dumps({"title": title, "body": body}, ensure_ascii=False),
            vapid_private_key=VAPID_PRIVATE_KEY,
            vapid_claims={"sub": VAPID_CLAIMS_SUB},
        )
        return True
    except Exception as err:
        print(f"[CANH BAO WEB PUSH] {err}")
        return False


def _da_qua_gio_trong_ngay(gio_nhac_str, now):
    try:
        hh, mm = map(int, gio_nhac_str.split(":"))
        target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        return now >= target
    except Exception:
        return False


def quet_va_gui_nhac_cho_tat_ca_user():
    """Quét mọi người dùng và gửi push khi tới giờ mà không cần mở app."""
    now = datetime.now()
    today_str = now.strftime("%Y-%m-%d")
    so_da_gui = 0

    if not os.path.isdir(THU_MUC_NGUOI_DUNG):
        return 0

    for fname in os.listdir(THU_MUC_NGUOI_DUNG):
        if not fname.startswith("state_") or not fname.endswith(".json"):
            continue
        user_id = fname[len("state_"):-len(".json")]
        tep_state = os.path.join(THU_MUC_NGUOI_DUNG, fname)
        try:
            _, trang_thai = _tai_tu_va_trang_thai(user_id)
            if not bool(trang_thai.get("bat_nhac_hoc", True)):
                continue
            gio_nhac = str(trang_thai.get("gio_nhac_hoc") or "").strip()
            if not re.match(r"^\d{2}:\d{2}$", gio_nhac):
                continue
            if not _da_qua_gio_trong_ngay(gio_nhac, now):
                continue

            slot_key = f"{today_str}_{gio_nhac}"
            if trang_thai.get("da_gui_push_slot") == slot_key:
                continue

            loi_nhac = trang_thai.get("loi_nhac_hoc") or "Đã đến giờ học — vào ôn vài từ vựng nhé!"
            if gui_push_cho_nguoi_dung(trang_thai, "Nhắc học từ vựng du lịch", loi_nhac):
                trang_thai["da_gui_push_slot"] = slot_key
                ghi_json(tep_state, trang_thai)
                so_da_gui += 1
        except Exception as err:
            print(f"[LOI QUET NHAC NEN {user_id}] {err}")

    return so_da_gui


def _vong_lap_nhac_nen():
    while True:
        try:
            quet_va_gui_nhac_cho_tat_ca_user()
        except Exception as err:
            print(f"[LOI VONG LAP NHAC NEN] {err}")
        time.sleep(20)


def khoi_dong_luong_nhac_nen():
    global _DA_KHOI_DONG_NEN
    with _KHOA_NEN:
        if _DA_KHOI_DONG_NEN:
            return
        t = threading.Thread(target=_vong_lap_nhac_nen, daemon=True)
        t.start()
        _DA_KHOI_DONG_NEN = True


@app.route("/sw.js")
def service_worker():
    resp = Response(SERVICE_WORKER_JS, mimetype="application/javascript")
    resp.headers["Service-Worker-Allowed"] = "/"
    return resp


@app.route("/manifest.json")
def manifest_json():
    data = {
        "name": "Học Từ Vựng Du Lịch",
        "short_name": "Từ Vựng",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#0f172a",
        "theme_color": "#0f172a",
    }
    return jsonify(data)


@app.route("/dang-ky-push", methods=["POST"])
def dang_ky_push():
    user_id, _ = _lay_hoac_tao_user_id()
    tep_state = _tep_trang_thai_cua_user(user_id)
    try:
        _, trang_thai = _tai_tu_va_trang_thai(user_id)
        payload = request.get_json(silent=True) or {}
        sub = payload.get("subscription")
        if isinstance(sub, dict) and sub.get("endpoint"):
            trang_thai["push_subscription"] = sub
            ghi_json(tep_state, trang_thai)
        resp = make_response(jsonify({"ok": True}))
        return _gan_cookie_user(resp, user_id)
    except Exception as err:
        resp = make_response(jsonify({"ok": False, "error": str(err)}), 500)
        return _gan_cookie_user(resp, user_id)


@app.route("/gui-nhac-den-gio", methods=["GET", "POST"])
def gui_nhac_den_gio():
    so_da_gui = quet_va_gui_nhac_cho_tat_ca_user()
    return jsonify({"ok": True, "sent": so_da_gui})


@app.route("/trang-thai-push.json", methods=["GET"])
def trang_thai_push_json():
    user_id, _ = _lay_hoac_tao_user_id()
    _, trang_thai = _tai_tu_va_trang_thai(user_id)
    has_sub = bool(isinstance(trang_thai.get("push_subscription"), dict) and trang_thai["push_subscription"].get("endpoint"))
    resp = make_response(jsonify({
        "ok": True,
        "has_subscription": has_sub,
        "has_vapid": bool(VAPID_PUBLIC_KEY and VAPID_PRIVATE_KEY),
        "gio_nhac_hoc": trang_thai.get("gio_nhac_hoc"),
        "bat_nhac_hoc": bool(trang_thai.get("bat_nhac_hoc", True)),
        "da_gui_push_slot": trang_thai.get("da_gui_push_slot"),
    }))
    return _gan_cookie_user(resp, user_id)


@app.route("/")
def trang_chu():
    khoi_dong_luong_nhac_nen()
    user_id, _ = _lay_hoac_tao_user_id()
    tep_state = _tep_trang_thai_cua_user(user_id)
    try:
        danh_sach_tu, trang_thai = _tai_tu_va_trang_thai(user_id)
        if not danh_sach_tu:
            resp = make_response("Không có dữ liệu từ vựng trong words_travel.json", 400)
            return _gan_cookie_user(resp, user_id)

        _cap_nhat_gio_ranh_tu_dong(trang_thai)

        danh_sach_chu_de = _lay_danh_sach_chu_de(danh_sach_tu)
        chu_de_dang_chon = _chuan_khop_chu_de(
            trang_thai.get("chu_de_dang_chon", "Tất cả"),
            danh_sach_chu_de,
        )
        trang_thai["chu_de_dang_chon"] = chu_de_dang_chon

        tu_theo_chu_de = _loc_tu_theo_chu_de(danh_sach_tu, chu_de_dang_chon)
        nhom_hoc = tu_theo_chu_de if tu_theo_chu_de else danh_sach_tu

        tu_hien_tai = _lay_tu_theo_id_hoac_mac_dinh(nhom_hoc, trang_thai)
        if "id" in tu_hien_tai:
            trang_thai["tu_hien_tai_id"] = tu_hien_tai["id"]

        _, kha_nang, chu_ky = lay_tu_hien_tai(nhom_hoc, trang_thai)
        tu = tu_hien_tai

        try:
            ghi_json(tep_state, trang_thai)
        except Exception as err:
            print(f"[CANH BAO] Khong ghi duoc state cua {user_id}: {err}")

        moc_hien_tai = thoi_diem_hien_tai()
        bang_xep_hang = []
        for item in nhom_hoc:
            try:
                kn = tinh_kha_nang_nho(item, moc_hien_tai)
            except Exception:
                kn = 0.0
            bang_xep_hang.append({
                "tu": item.get("tu", ""),
                "kha_nang": kn,
                "do_ben": item.get("do_ben", 0.5),
            })
        bang_xep_hang.sort(key=lambda x: x["kha_nang"])

        da_nho_ids = set(trang_thai.get("da_nho_ids", []))
        so_lan_on_map = trang_thai.get("so_lan_on_theo_tu", {})
        danh_sach_da_nho = []
        for item in danh_sach_tu:
            tid = item.get("id")
            if tid in da_nho_ids:
                ban_ghi = dict(item)
                ban_ghi["so_lan_on"] = int(so_lan_on_map.get(str(tid), 0))
                danh_sach_da_nho.append(ban_ghi)

        so_da_nho = len(danh_sach_da_nho)
        tong_tu = len(danh_sach_tu)

        da_nho_trong_nhom = sum(
            1 for item in nhom_hoc if item.get("id") in da_nho_ids
        )
        da_hoc_het_chu_de = len(nhom_hoc) > 0 and da_nho_trong_nhom >= len(nhom_hoc)

        thong_bao = trang_thai.pop("thong_bao", "")
        if thong_bao:
            try:
                ghi_json(tep_state, trang_thai)
            except Exception:
                pass

        html = render_template_string(
            GIAO_DIEN,
            tu=tu,
            kha_nang=kha_nang,
            chu_ky=chu_ky,
            so_da_nho=so_da_nho,
            tong_tu=tong_tu,
            so_cau_test=len(tu_theo_chu_de),
            danh_sach_chu_de=danh_sach_chu_de,
            chu_de_dang_chon=chu_de_dang_chon,
            che_do_1_tu=bool(trang_thai.get("che_do_1_tu", False)),
            danh_sach_da_nho=danh_sach_da_nho,
            da_hoc_het_chu_de=da_hoc_het_chu_de,
            bang_xep_hang=bang_xep_hang,
            hinh_nen=trang_thai.get("hinh_nen", ""),
            danh_sach_test_json=json.dumps(tu_theo_chu_de, ensure_ascii=False),
            gio_nhac_hoc=trang_thai.get("gio_nhac_hoc", "20:00"),
            loi_nhac_hoc=trang_thai.get("loi_nhac_hoc", ""),
            bat_nhac_hoc=bool(trang_thai.get("bat_nhac_hoc", True)),
            tu_dong_gio_ranh=bool(trang_thai.get("tu_dong_gio_ranh", True)),
            lich_su_gio_ranh=trang_thai.get("lich_su_gio_ranh", [])[-5:],
            vapid_public_key=VAPID_PUBLIC_KEY,
            thong_bao=thong_bao,
        )
        return _gan_cookie_user(make_response(html), user_id)
    except Exception as err:
        print(f"[LOI TRANG CHU] {err}")
        danh_sach_tu, trang_thai = _tai_tu_va_trang_thai(user_id)
        if danh_sach_tu:
            ds_cd = _lay_danh_sach_chu_de(danh_sach_tu)
            cd_hien_tai = _chuan_khop_chu_de(trang_thai.get("chu_de_dang_chon", "Tất cả"), ds_cd)
            tu_theo_cd = _loc_tu_theo_chu_de(danh_sach_tu, cd_hien_tai)
            tu_du_phong = _lay_tu_theo_id_hoac_mac_dinh(tu_theo_cd or danh_sach_tu, trang_thai)
            da_nho_ids = set(trang_thai.get("da_nho_ids", []))
            danh_sach_da_nho = [item for item in danh_sach_tu if item.get("id") in da_nho_ids]
            html = render_template_string(
                GIAO_DIEN,
                tu=tu_du_phong,
                kha_nang=0.5,
                chu_ky=1,
                so_da_nho=len(danh_sach_da_nho),
                tong_tu=len(danh_sach_tu),
                so_cau_test=len(tu_theo_cd),
                danh_sach_chu_de=ds_cd,
                chu_de_dang_chon=cd_hien_tai,
                che_do_1_tu=bool(trang_thai.get("che_do_1_tu", False)),
                danh_sach_da_nho=danh_sach_da_nho,
                da_hoc_het_chu_de=False,
                bang_xep_hang=[],
                hinh_nen=trang_thai.get("hinh_nen", ""),
                danh_sach_test_json=json.dumps(tu_theo_cd, ensure_ascii=False),
                gio_nhac_hoc=trang_thai.get("gio_nhac_hoc", "20:00"),
                loi_nhac_hoc=trang_thai.get("loi_nhac_hoc", ""),
                bat_nhac_hoc=bool(trang_thai.get("bat_nhac_hoc", True)),
                tu_dong_gio_ranh=bool(trang_thai.get("tu_dong_gio_ranh", True)),
                lich_su_gio_ranh=trang_thai.get("lich_su_gio_ranh", [])[-5:],
                vapid_public_key=VAPID_PUBLIC_KEY,
                thong_bao="",
            )
            return _gan_cookie_user(make_response(html), user_id)
        return _gan_cookie_user(make_response("Lỗi hiển thị dữ liệu từ vựng", 500), user_id)


@app.route("/cai-dat-nhac-hoc", methods=["POST"])
def cai_dat_nhac_hoc():
    user_id, _ = _lay_hoac_tao_user_id()
    tep_state = _tep_trang_thai_cua_user(user_id)
    try:
        _, trang_thai = _tai_tu_va_trang_thai(user_id)
        gio_moi = (request.form.get("gio_nhac_hoc") or "").strip()
        if re.match(r"^\d{2}:\d{2}$", gio_moi):
            trang_thai["gio_nhac_hoc"] = gio_moi

        loi_moi = (request.form.get("loi_nhac_hoc") or "").strip()
        if loi_moi:
            trang_thai["loi_nhac_hoc"] = loi_moi

        trang_thai["tu_dong_gio_ranh"] = request.form.get("tu_dong_gio_ranh") == "1"
        trang_thai["bat_nhac_hoc"] = request.form.get("bat_nhac_hoc") == "1"
        trang_thai["thong_bao"] = f"Đã lưu lịch nhắc học lúc {trang_thai['gio_nhac_hoc']}."
        ghi_json(tep_state, trang_thai)
    except Exception as err:
        print(f"[LOI CAI DAT NHAC HOC] {err}")
    return _gan_cookie_user(make_response(redirect(url_for("trang_chu"))), user_id)


@app.route("/chon-chu-de", methods=["POST"])
def chon_chu_de():
    user_id, _ = _lay_hoac_tao_user_id()
    tep_state = _tep_trang_thai_cua_user(user_id)
    try:
        danh_sach_tu, trang_thai = _tai_tu_va_trang_thai(user_id)
        ds_cd = _lay_danh_sach_chu_de(danh_sach_tu)
        chu_de_moi = _chuan_khop_chu_de(
            request.form.get("chu_de", "Tất cả"),
            ds_cd,
        )
        trang_thai["chu_de_dang_chon"] = chu_de_moi
        tu_theo_chu_de = _loc_tu_theo_chu_de(danh_sach_tu, chu_de_moi)
        if tu_theo_chu_de and "id" in tu_theo_chu_de[0]:
            trang_thai["tu_hien_tai_id"] = tu_theo_chu_de[0]["id"]
        ghi_json(tep_state, trang_thai)
    except Exception as err:
        print(f"[LOI CHON CHU DE] {err}")
    return _gan_cookie_user(make_response(redirect(url_for("trang_chu"))), user_id)


@app.route("/doi-che-do-1-tu", methods=["POST"])
def doi_che_do_1_tu():
    user_id, _ = _lay_hoac_tao_user_id()
    tep_state = _tep_trang_thai_cua_user(user_id)
    try:
        _, trang_thai = _tai_tu_va_trang_thai(user_id)
        trang_thai["che_do_1_tu"] = not bool(trang_thai.get("che_do_1_tu", False))
        ghi_json(tep_state, trang_thai)
    except Exception as err:
        print(f"[LOI DOI CHE DO 1 TU] {err}")
    return _gan_cookie_user(make_response(redirect(url_for("trang_chu"))), user_id)


@app.route("/thao-tac", methods=["POST"])
def thao_tac():
    user_id, _ = _lay_hoac_tao_user_id()
    tep_state = _tep_trang_thai_cua_user(user_id)
    try:
        danh_sach_tu, trang_thai = _tai_tu_va_trang_thai(user_id)
        if danh_sach_tu:
            _cap_nhat_gio_ranh_tu_dong(trang_thai)

            giu_che_do_1_tu = bool(trang_thai.get("che_do_1_tu", False))
            chu_de_dang_chon = trang_thai.get("chu_de_dang_chon", "Tất cả")
            tu_theo_chu_de = _loc_tu_theo_chu_de(danh_sach_tu, chu_de_dang_chon)
            nhom_hoc = tu_theo_chu_de if tu_theo_chu_de else danh_sach_tu

            tu_truoc = _lay_tu_theo_id_hoac_mac_dinh(nhom_hoc, trang_thai)
            id_truoc = tu_truoc.get("id")
            if id_truoc is not None:
                trang_thai["tu_hien_tai_id"] = id_truoc

            try:
                lay_tu_hien_tai(nhom_hoc, trang_thai)
            except Exception as err:
                print(f"[CANH BAO lay_tu_hien_tai] {err}")

            ket_qua = request.form.get("ket_qua", "chua_nho")
            da_nho = ket_qua == "da_nho"

            try:
                cap_nhat_sau_thao_tac(danh_sach_tu, trang_thai, da_nho)
            except Exception as err:
                print(f"[CANH BAO cap_nhat_sau_thao_tac] {err}")

            trang_thai["chu_de_dang_chon"] = chu_de_dang_chon
            if id_truoc is not None:
                trang_thai["tu_hien_tai_id"] = id_truoc

            da_nho_ids = trang_thai.get("da_nho_ids", [])
            so_lan_on_map = trang_thai.get("so_lan_on_theo_tu", {})

            if da_nho:
                if id_truoc is not None:
                    key_id = str(id_truoc)
                    so_lan_on_map[key_id] = int(so_lan_on_map.get(key_id, 0)) + 1
                    if id_truoc not in da_nho_ids:
                        da_nho_ids.append(id_truoc)
                trang_thai["so_lan_on_theo_tu"] = so_lan_on_map
                trang_thai["da_nho_ids"] = da_nho_ids
                _chuyen_tu_ke_tiep(nhom_hoc, trang_thai)
            else:
                trang_thai["da_nho_ids"] = da_nho_ids
                if id_truoc is not None:
                    trang_thai["tu_hien_tai_id"] = id_truoc

            trang_thai["che_do_1_tu"] = giu_che_do_1_tu

            try:
                ghi_json(tep_state, trang_thai)
            except Exception as err:
                print(f"[CANH BAO ghi_json] {err}")
    except Exception as err:
        print(f"[LOI THAO TAC] {err}")
    return _gan_cookie_user(make_response(redirect(url_for("trang_chu"))), user_id)


@app.route("/them-tu", methods=["POST"])
def them_tu_moi():
    user_id, _ = _lay_hoac_tao_user_id()
    tep_state = _tep_trang_thai_cua_user(user_id)
    try:
        danh_sach_tu, trang_thai = _tai_tu_va_trang_thai(user_id)
        tu = _lam_sach_tu_chuoi(request.form.get("tu", "").strip())
        nghia = request.form.get("nghia", "").strip()
        chu_de = request.form.get("chu_de", "").strip() or "Du lịch"
        phien_am = request.form.get("phien_am", "").strip() or ""
        vi_du = _lam_sach_vi_du_chuoi(
            request.form.get("vi_du", "").strip() or f"I used the phrase '{tu}' during my trip."
        )

        if tu and nghia:
            max_id = max([int(item.get("id", 0)) for item in danh_sach_tu if str(item.get("id", "")).isdigit()] + [0])
            tu_moi = {
                "id": max_id + 1,
                "chu_de": chu_de,
                "tu": tu,
                "phien_am": phien_am,
                "nghia": nghia,
                "vi_du": vi_du,
                "do_ben": 0.5,
                "so_lan_on": 0,
            }
            danh_sach_tu.append(tu_moi)
            trang_thai["chu_de_dang_chon"] = chu_de
            trang_thai["tu_hien_tai_id"] = tu_moi["id"]
            trang_thai["thong_bao"] = f"Đã thêm từ '{tu}' ({nghia}) vào chủ đề '{chu_de}'."
            ghi_json(TEP_TU_VUNG, danh_sach_tu)
            ghi_json(tep_state, trang_thai)
    except Exception as err:
        print(f"[LOI THEM TU] {err}")
    return _gan_cookie_user(make_response(redirect(url_for("trang_chu"))), user_id)


@app.route("/doi-anh-nen", methods=["POST"])
def doi_anh_nen():
    user_id, _ = _lay_hoac_tao_user_id()
    tep_state = _tep_trang_thai_cua_user(user_id)
    try:
        _, trang_thai = _tai_tu_va_trang_thai(user_id)
        tep = request.files.get("file_anh")

        if tep and tep.filename:
            phan_mo_rong = os.path.splitext(tep.filename)[1].lower()
            if phan_mo_rong in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
                ten_tep = f"{user_id}_{uuid4().hex[:8]}{phan_mo_rong}"
                duong_dan_luu = os.path.join(THU_MUC_ANH, ten_tep)
                tep.save(duong_dan_luu)
                trang_thai["hinh_nen"] = url_for("static", filename=f"uploads/{ten_tep}")

        ghi_json(tep_state, trang_thai)
    except Exception as err:
        print(f"[LOI DOI ANH NEN] {err}")
    return _gan_cookie_user(make_response(redirect(url_for("trang_chu"))), user_id)


@app.route("/xoa-anh-nen", methods=["POST"])
def xoa_anh_nen():
    user_id, _ = _lay_hoac_tao_user_id()
    tep_state = _tep_trang_thai_cua_user(user_id)
    try:
        _, trang_thai = _tai_tu_va_trang_thai(user_id)
        trang_thai["hinh_nen"] = ""
        ghi_json(tep_state, trang_thai)
    except Exception as err:
        print(f"[LOI XOA ANH NEN] {err}")
    return _gan_cookie_user(make_response(redirect(url_for("trang_chu"))), user_id)


@app.route("/trang-thai.json", methods=["GET"])
def xem_trang_thai_json():
    user_id, _ = _lay_hoac_tao_user_id()
    _, trang_thai = _tai_tu_va_trang_thai(user_id)
    resp = make_response(jsonify(json.loads(json.dumps(trang_thai, default=str))))
    return _gan_cookie_user(resp, user_id)


khoi_dong_luong_nhac_nen()

if __name__ == "__main__":
    cong = int(os.environ.get("PORT", "5000"))
    che_do_debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=cong, debug=che_do_debug)