import json
import os
from uuid import uuid4
from flask import Flask, jsonify, redirect, render_template_string, request, url_for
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

TEP_TU_VUNG = os.path.join(THU_MUC_DU_LIEU, "words_travel.json")
TEP_TRANG_THAI = os.path.join(THU_MUC_DU_LIEU, "state.json")
THU_MUC_ANH = os.path.join("static", "uploads")
os.makedirs(THU_MUC_ANH, exist_ok=True)


GIAO_DIEN = """
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="apple-mobile-web-app-capable" content="yes" />
  <meta name="mobile-web-app-capable" content="yes" />
  <title>Học Từ Vựng Du Lịch</title>
  <style>
    * { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif; }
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
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
      margin-top: 10px;
    }
    .trang-thai-am {
      margin-top: 6px;
      font-size: 12px;
      color: #93c5fd;
      min-height: 16px;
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
          class="nut-chu-de {% if cd == chu_de_dang_chon %}dang-chon{% endif %}"
        >{{ cd }}</button>
      {% endfor %}
    </form>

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
      <button type="button" class="nut-phu" onclick="phatAmTest(document.getElementById('tuAnh').innerText, 0.92)">Phát âm</button>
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
      <summary>Ghim ra màn hình chính điện thoại</summary>
      <div style="margin-top:8px; font-size:12px; color:#cbd5e1; line-height:1.5;">
        <div>• <strong>iPhone (Safari):</strong> bấm biểu tượng <em>Chia sẻ</em> → chọn <em>Thêm vào MH chính</em>.</div>
        <div>• <strong>Android (Chrome / Cốc Cốc):</strong> bấm dấu <em>⋮</em> → chọn <em>Thêm vào màn hình chính</em>.</div>
        <div style="margin-top:4px; color:#93c5fd;">Tip: Bật <em>Gọn 1 từ (Màn hình chính)</em> ở trên để mở màn hình chính chỉ tập trung đúng 1 từ.</div>
      </div>
    </details>

    <details class="hop-tuy-chinh">
      <summary>Từ đã ôn / đã nhớ ({{ so_da_nho }}/{{ tong_tu }})</summary>
      <div class="danh-sach-da-on">
        {% if danh_sach_da_nho %}
          {% for item in danh_sach_da_nho %}
            <div>• <strong>{{ item.tu }}</strong> [{{ item.chu_de }}]: {{ item.nghia }}</div>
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
      <summary>Bài test ({{ tong_tu_loc }} từ)</summary>
      <div style="margin-top:8px;">
        <div id="tieuDeTest" style="font-weight:700; color:#a5b4fc; font-size:13px;">
          Kiểm tra từ vựng trong "{{ chu_de_dang_chon }}"
        </div>
        <div id="noiDungCauHoi" style="margin-top:8px;">
          <button type="button" class="nut-luu" onclick="batDauTest()">Bắt đầu bài test</button>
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
    const DU_LIEU_TEST = {{ danh_sach_test_json | safe }};
    let cauHoiTest = [];
    let chiSoCau = 0;
    let soCauDung = 0;
    let audioHienTai = null;

    function chuanHoaVanBanDoc(chu) {
      if (!chu) return "";
      return String(chu).replace(/#\d+/g, "").replace(/\s+/g, " ").trim();
    }

    function capNhatTrangThaiAm(msg) {
      const el = document.getElementById("trangThaiAmTest");
      if (el) el.innerText = msg || "";
    }

    function dungMoiAmThanh() {
      try {
        if ("speechSynthesis" in window) {
          window.speechSynthesis.cancel();
        }
      } catch (e) {}
      try {
        if (audioHienTai) {
          audioHienTai.pause();
          audioHienTai.currentTime = 0;
        }
      } catch (e) {}
    }

    function phatBangAudio(vanBan, tocDo) {
      return new Promise((resolve) => {
        try {
          if (audioHienTai) {
            audioHienTai.pause();
          }
          const laTiengViet = /[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]/i.test(vanBan);
          const lang = laTiengViet ? "vi" : "en";
          const url =
            "https://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob&tl=" +
            encodeURIComponent(lang) +
            "&q=" +
            encodeURIComponent(vanBan.slice(0, 200));

          const audio = new Audio(url);
          audioHienTai = audio;
          audio.playbackRate = typeof tocDo === "number" ? tocDo : 0.92;
          audio.onended = () => {
            capNhatTrangThaiAm("");
            resolve(true);
          };
          audio.onerror = () => {
            capNhatTrangThaiAm("Không phát được âm thanh trên thiết bị này.");
            resolve(false);
          };
          const prom = audio.play();
          if (prom && typeof prom.then === "function") {
            prom.then(() => resolve(true)).catch(() => {
              capNhatTrangThaiAm("Hãy bật âm lượng media của điện thoại để nghe.");
              resolve(false);
            });
          } else {
            resolve(true);
          }
        } catch (e) {
          resolve(false);
        }
      });
    }

    function phatAmTest(chu, tocDo, nhanPhu) {
      const vanBan = chuanHoaVanBanDoc(chu);
      if (!vanBan) return;
      const rate = typeof tocDo === "number" ? tocDo : 0.92;
      const moTa = nhanPhu ? `${nhanPhu}: "${vanBan}"` : `Đang đọc: "${vanBan}"`;

      dungMoiAmThanh();
      capNhatTrangThaiAm(moTa);

      let daBatDauSpeech = false;
      if ("speechSynthesis" in window && typeof SpeechSynthesisUtterance !== "undefined") {
        try {
          const utt = new SpeechSynthesisUtterance(vanBan);
          utt.lang = "en-US";
          utt.rate = rate;

          const voices = window.speechSynthesis.getVoices ? window.speechSynthesis.getVoices() : [];
          const giongEn = voices.find((v) => v.lang && v.lang.toLowerCase().startsWith("en"));
          if (giongEn) utt.voice = giongEn;

          utt.onstart = () => {
            daBatDauSpeech = true;
            capNhatTrangThaiAm(moTa);
          };
          utt.onend = () => {
            capNhatTrangThaiAm("");
          };
          utt.onerror = () => {
            if (!daBatDauSpeech) {
              phatBangAudio(vanBan, rate);
            } else {
              capNhatTrangThaiAm("");
            }
          };

          window.speechSynthesis.speak(utt);

          setTimeout(() => {
            const dangChay = window.speechSynthesis.speaking || window.speechSynthesis.pending;
            if (!daBatDauSpeech && !dangChay) {
              phatBangAudio(vanBan, rate);
            }
          }, 260);
          return;
        } catch (e) {}
      }

      phatBangAudio(vanBan, rate);
    }

    if ("speechSynthesis" in window && typeof window.speechSynthesis.onvoiceschanged !== "undefined") {
      window.speechSynthesis.onvoiceschanged = () => {
        try {
          window.speechSynthesis.getVoices();
        } catch (e) {}
      };
    }

    function chamThePhatAm() {
      const el = document.getElementById("tuAnh");
      if (el) phatAmTest(el.innerText, 0.92, "Phát âm");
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
      if (!Array.isArray(DU_LIEU_TEST) || DU_LIEU_TEST.length === 0) return;
      const khoi = document.getElementById("khoiBaiTest");
      if (khoi) khoi.open = true;
      cauHoiTest = tronMang(DU_LIEU_TEST).map((item) => {
        const dapAnDung = item.nghia || "";
        const nhieu = tronMang(
          DU_LIEU_TEST.filter((x) => x.id !== item.id && x.nghia)
        )
          .slice(0, 3)
          .map((x) => x.nghia);
        const luaChon = tronMang([dapAnDung, ...nhieu]);
        return {
          tu: item.tu || "",
          phien_am: item.phien_am || "",
          vi_du: item.vi_du || "",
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

      dungMoiAmThanh();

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
        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
          <div>
            <div style="font-size:20px; font-weight:800; color:#ffffff;">${q.tu}</div>
            <div style="font-size:13px; color:#fcd34d;">${q.phien_am}</div>
          </div>
          <div style="display:flex; gap:6px;">
            <button type="button" class="nut-phu" onclick="phatAmTest(${JSON.stringify(q.tu)}, 0.92, 'Nghe lại từ')">Nghe từ</button>
            <button type="button" class="nut-phu" onclick="phatAmTest(${JSON.stringify(q.tu)}, 0.7, 'Nghe chậm')">Chậm</button>
          </div>
        </div>
        <div id="trangThaiAmTest" class="trang-thai-am">Bấm "Nghe từ" hoặc "Chậm" để nghe phát âm.</div>
        <div style="font-size:12px; color:#cbd5e1; margin-top:4px;">Chọn nghĩa tiếng Việt đúng:</div>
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
          ? `<button type="button" class="nut-phu" style="width:100%; margin-top:6px;" onclick="phatAmTest(${JSON.stringify(q.vi_du)}, 0.9, 'Nghe ví dụ')">Nghe lại câu ví dụ</button>`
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
              <button type="button" class="nut-phu" onclick="phatAmTest(${JSON.stringify(q.tu)}, 0.92, 'Nghe lại từ')">Nghe lại từ</button>
              <button type="button" class="nut-phu" onclick="phatAmTest(${JSON.stringify(q.tu)}, 0.7, 'Nghe chậm')">Nghe chậm</button>
            </div>
            ${nutNgheViDu}
            <button type="button" class="nut-luu" onclick="chuyenCauTestTiep()">${nutKeTiepText}</button>
          </div>
        `;
      }
    }

    function chuyenCauTestTiep() {
      dungMoiAmThanh();
      chiSoCau += 1;
      hienThiCauHoi();
    }
  </script>
</body>
</html>
"""


def _tai_tu_va_trang_thai():
    danh_sach_tu = doc_json(TEP_TU_VUNG, [])
    if not isinstance(danh_sach_tu, list):
        danh_sach_tu = []
    trang_thai_goc = doc_json(TEP_TRANG_THAI, {})
    if not isinstance(trang_thai_goc, dict):
        trang_thai_goc = {}
    trang_thai = chuan_hoa_trang_thai(trang_thai_goc)
    if not isinstance(trang_thai, dict):
        trang_thai = {}
    for k, v in trang_thai_goc.items():
        if k not in trang_thai:
            trang_thai[k] = v

    da_nho_ids = trang_thai.get("da_nho_ids", [])
    if not isinstance(da_nho_ids, list):
        da_nho_ids = []
    for item in danh_sach_tu:
        if item.get("so_lan_on", 0) > 0 and item.get("id") not in da_nho_ids:
            da_nho_ids.append(item.get("id"))
    trang_thai["da_nho_ids"] = da_nho_ids

    if not trang_thai.get("chu_de_dang_chon"):
        trang_thai["chu_de_dang_chon"] = "Tất cả"

    trang_thai["che_do_1_tu"] = bool(trang_thai.get("che_do_1_tu", False))

    return danh_sach_tu, trang_thai


def _lay_danh_sach_chu_de(danh_sach_tu):
    chu_de_co_san = []
    for item in danh_sach_tu:
        cd = (item.get("chu_de") or "").strip()
        if cd and cd not in chu_de_co_san:
            chu_de_co_san.append(cd)
    return ["Tất cả"] + chu_de_co_san


def _loc_tu_theo_chu_de(danh_sach_tu, chu_de_dang_chon):
    if not chu_de_dang_chon or chu_de_dang_chon == "Tất cả":
        return danh_sach_tu
    ket_qua = [item for item in danh_sach_tu if (item.get("chu_de") or "").strip() == chu_de_dang_chon]
    return ket_qua if ket_qua else danh_sach_tu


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


@app.route("/")
def trang_chu():
    try:
        danh_sach_tu, trang_thai = _tai_tu_va_trang_thai()
        if not danh_sach_tu:
            return "Không có dữ liệu từ vựng trong words_travel.json", 400

        danh_sach_chu_de = _lay_danh_sach_chu_de(danh_sach_tu)
        chu_de_dang_chon = trang_thai.get("chu_de_dang_chon", "Tất cả")
        if chu_de_dang_chon not in danh_sach_chu_de:
            chu_de_dang_chon = "Tất cả"
            trang_thai["chu_de_dang_chon"] = "Tất cả"

        tu_theo_chu_de = _loc_tu_theo_chu_de(danh_sach_tu, chu_de_dang_chon)
        tu_hien_tai = _lay_tu_theo_id_hoac_mac_dinh(tu_theo_chu_de, trang_thai)
        if "id" in tu_hien_tai:
            trang_thai["tu_hien_tai_id"] = tu_hien_tai["id"]

        tu, kha_nang, chu_ky = lay_tu_hien_tai(tu_theo_chu_de, trang_thai)
        if not isinstance(tu, dict) or tu.get("id") != tu_hien_tai.get("id"):
            tu = tu_hien_tai
            if "id" in tu:
                trang_thai["tu_hien_tai_id"] = tu["id"]

        try:
            ghi_json(TEP_TRANG_THAI, trang_thai)
        except Exception as err:
            print(f"[CANH BAO] Khong ghi duoc state.json: {err}")

        moc_hien_tai = thoi_diem_hien_tai()
        bang_xep_hang = []
        for item in tu_theo_chu_de:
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
        danh_sach_da_nho = [
            item for item in danh_sach_tu if item.get("id") in da_nho_ids or item.get("so_lan_on", 0) > 0
        ]
        so_da_nho = len(danh_sach_da_nho)
        tong_tu = len(danh_sach_tu)

        da_nho_trong_nhom = sum(
            1 for item in tu_theo_chu_de if item.get("id") in da_nho_ids or item.get("so_lan_on", 0) > 0
        )
        da_hoc_het_chu_de = len(tu_theo_chu_de) > 0 and da_nho_trong_nhom >= len(tu_theo_chu_de)

        thong_bao = trang_thai.pop("thong_bao", "")
        if thong_bao:
            try:
                ghi_json(TEP_TRANG_THAI, trang_thai)
            except Exception:
                pass

        return render_template_string(
            GIAO_DIEN,
            tu=tu,
            kha_nang=kha_nang,
            chu_ky=chu_ky,
            so_da_nho=so_da_nho,
            tong_tu=tong_tu,
            tong_tu_loc=len(tu_theo_chu_de),
            danh_sach_chu_de=danh_sach_chu_de,
            chu_de_dang_chon=chu_de_dang_chon,
            che_do_1_tu=bool(trang_thai.get("che_do_1_tu", False)),
            danh_sach_da_nho=danh_sach_da_nho,
            da_hoc_het_chu_de=da_hoc_het_chu_de,
            bang_xep_hang=bang_xep_hang,
            hinh_nen=trang_thai.get("hinh_nen", ""),
            danh_sach_test_json=json.dumps(tu_theo_chu_de, ensure_ascii=False),
            thong_bao=thong_bao,
        )
    except Exception as err:
        print(f"[LOI TRANG CHU] {err}")
        danh_sach_tu, trang_thai = _tai_tu_va_trang_thai()
        if danh_sach_tu:
            tu_du_phong = _lay_tu_theo_id_hoac_mac_dinh(danh_sach_tu, trang_thai)
            return render_template_string(
                GIAO_DIEN,
                tu=tu_du_phong,
                kha_nang=0.5,
                chu_ky=1,
                so_da_nho=0,
                tong_tu=len(danh_sach_tu),
                tong_tu_loc=len(danh_sach_tu),
                danh_sach_chu_de=_lay_danh_sach_chu_de(danh_sach_tu),
                chu_de_dang_chon="Tất cả",
                che_do_1_tu=bool(trang_thai.get("che_do_1_tu", False)),
                danh_sach_da_nho=[],
                da_hoc_het_chu_de=False,
                bang_xep_hang=[],
                hinh_nen=trang_thai.get("hinh_nen", ""),
                danh_sach_test_json=json.dumps(danh_sach_tu, ensure_ascii=False),
                thong_bao="",
            )
        return "Lỗi hiển thị dữ liệu từ vựng", 500


@app.route("/chon-chu-de", methods=["POST"])
def chon_chu_de():
    try:
        danh_sach_tu, trang_thai = _tai_tu_va_trang_thai()
        chu_de_moi = request.form.get("chu_de", "Tất cả").strip() or "Tất cả"
        trang_thai["chu_de_dang_chon"] = chu_de_moi
        tu_theo_chu_de = _loc_tu_theo_chu_de(danh_sach_tu, chu_de_moi)
        if tu_theo_chu_de and "id" in tu_theo_chu_de[0]:
            trang_thai["tu_hien_tai_id"] = tu_theo_chu_de[0]["id"]
        ghi_json(TEP_TRANG_THAI, trang_thai)
    except Exception as err:
        print(f"[LOI CHON CHU DE] {err}")
    return redirect(url_for("trang_chu"))


@app.route("/doi-che-do-1-tu", methods=["POST"])
def doi_che_do_1_tu():
    try:
        _, trang_thai = _tai_tu_va_trang_thai()
        trang_thai["che_do_1_tu"] = not bool(trang_thai.get("che_do_1_tu", False))
        ghi_json(TEP_TRANG_THAI, trang_thai)
    except Exception as err:
        print(f"[LOI DOI CHE DO 1 TU] {err}")
    return redirect(url_for("trang_chu"))


@app.route("/thao-tac", methods=["POST"])
def thao_tac():
    try:
        danh_sach_tu, trang_thai = _tai_tu_va_trang_thai()
        if danh_sach_tu:
            giu_che_do_1_tu = bool(trang_thai.get("che_do_1_tu", False))
            chu_de_dang_chon = trang_thai.get("chu_de_dang_chon", "Tất cả")
            tu_theo_chu_de = _loc_tu_theo_chu_de(danh_sach_tu, chu_de_dang_chon)

            tu_truoc = _lay_tu_theo_id_hoac_mac_dinh(tu_theo_chu_de, trang_thai)
            id_truoc = tu_truoc.get("id")
            if id_truoc is not None:
                trang_thai["tu_hien_tai_id"] = id_truoc

            try:
                lay_tu_hien_tai(tu_theo_chu_de, trang_thai)
            except Exception as err:
                print(f"[CANH BAO lay_tu_hien_tai] {err}")

            ket_qua = request.form.get("ket_qua", "chua_nho")
            da_nho = ket_qua == "da_nho"

            try:
                cap_nhat_sau_thao_tac(danh_sach_tu, trang_thai, da_nho)
            except Exception as err:
                print(f"[CANH BAO cap_nhat_sau_thao_tac] {err}")

            if da_nho:
                for item in danh_sach_tu:
                    if item.get("id") == id_truoc:
                        item["so_lan_on"] = int(item.get("so_lan_on", 0)) + 1
                da_nho_ids = trang_thai.get("da_nho_ids", [])
                if id_truoc is not None and id_truoc not in da_nho_ids:
                    da_nho_ids.append(id_truoc)
                trang_thai["da_nho_ids"] = da_nho_ids
                _chuyen_tu_ke_tiep(tu_theo_chu_de, trang_thai)
            else:
                if id_truoc is not None:
                    trang_thai["tu_hien_tai_id"] = id_truoc

            trang_thai["che_do_1_tu"] = giu_che_do_1_tu

            try:
                ghi_json(TEP_TU_VUNG, danh_sach_tu)
                ghi_json(TEP_TRANG_THAI, trang_thai)
            except Exception as err:
                print(f"[CANH BAO ghi_json] {err}")
    except Exception as err:
        print(f"[LOI THAO TAC] {err}")
    return redirect(url_for("trang_chu"))


@app.route("/them-tu", methods=["POST"])
def them_tu_moi():
    try:
        danh_sach_tu, trang_thai = _tai_tu_va_trang_thai()
        tu = request.form.get("tu", "").strip()
        nghia = request.form.get("nghia", "").strip()
        chu_de = request.form.get("chu_de", "").strip() or "Du lịch"
        phien_am = request.form.get("phien_am", "").strip() or ""
        vi_du = request.form.get("vi_du", "").strip() or f"I used the phrase '{tu}' during my trip."

        if tu and nghia:
            max_id = max([int(item.get("id", 0)) for item in danh_sach_tu] + [0])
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
            ghi_json(TEP_TRANG_THAI, trang_thai)
    except Exception as err:
        print(f"[LOI THEM TU] {err}")
    return redirect(url_for("trang_chu"))


@app.route("/doi-anh-nen", methods=["POST"])
def doi_anh_nen():
    try:
        _, trang_thai = _tai_tu_va_trang_thai()
        tep = request.files.get("file_anh")

        if tep and tep.filename:
            phan_mo_rong = os.path.splitext(tep.filename)[1].lower()
            if phan_mo_rong in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
                ten_tep = f"{uuid4().hex}{phan_mo_rong}"
                duong_dan_luu = os.path.join(THU_MUC_ANH, ten_tep)
                tep.save(duong_dan_luu)
                trang_thai["hinh_nen"] = url_for("static", filename=f"uploads/{ten_tep}")

        ghi_json(TEP_TRANG_THAI, trang_thai)
    except Exception as err:
        print(f"[LOI DOI ANH NEN] {err}")
    return redirect(url_for("trang_chu"))


@app.route("/xoa-anh-nen", methods=["POST"])
def xoa_anh_nen():
    try:
        _, trang_thai = _tai_tu_va_trang_thai()
        trang_thai["hinh_nen"] = ""
        ghi_json(TEP_TRANG_THAI, trang_thai)
    except Exception as err:
        print(f"[LOI XOA ANH NEN] {err}")
    return redirect(url_for("trang_chu"))


@app.route("/trang-thai.json", methods=["GET"])
def xem_trang_thai_json():
    _, trang_thai = _tai_tu_va_trang_thai()
    return jsonify(json.loads(json.dumps(trang_thai, default=str)))


if __name__ == "__main__":
    cong = int(os.environ.get("PORT", "5000"))
    che_do_debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=cong, debug=che_do_debug)