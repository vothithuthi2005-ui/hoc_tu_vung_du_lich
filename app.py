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
      max-width: 430px;
      background: rgba(30, 41, 59, 0.92);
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
    .the-tu {
      background: rgba(15, 23, 42, 0.85);
      border: 1px solid rgba(148, 163, 184, 0.28);
      border-radius: 20px;
      padding: 18px 16px;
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
      font-size: 15px;
      color: #fcd34d;
      margin-bottom: 8px;
    }
    .nghia-tu {
      font-size: 19px;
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
      padding: 9px 14px;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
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
      padding: 15px 10px;
      font-size: 14px;
      font-weight: 700;
      cursor: pointer;
    }
    .nut-da-nho {
      background: #059669;
      color: #ffffff;
      border: none;
      border-radius: 14px;
      padding: 15px 10px;
      font-size: 14px;
      font-weight: 700;
      cursor: pointer;
    }
    .hop-tuy-chinh {
      background: rgba(15, 23, 42, 0.75);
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
  </style>
</head>
<body>
  <div class="khung-dien-thoai">
    <div class="dau-trang">
      <span class="nhan-chu-de">{{ tu.chu_de }}</span>
      <span>Đã ôn: {{ so_da_on }}/{{ tong_tu }} từ</span>
    </div>

    <div class="the-tu" onclick="chamThePhatAm()">
      <div class="tu-tieng-anh" id="tuAnh">{{ tu.tu }}</div>
      <div class="phien-am">{{ tu.phien_am }}</div>
      <div class="nghia-tu">{{ tu.nghia }}</div>

      <div class="hop-nghia">
        <div class="vi-du">Ví dụ: "{{ tu.vi_du }}"</div>
      </div>
    </div>

    <div class="hang-nut-phu">
      <button type="button" class="nut-phu" onclick="docTu()">Phát âm</button>
    </div>

    <form method="post" action="{{ url_for('thao_tac') }}" class="nhom-nut-chinh">
      <button type="submit" name="ket_qua" value="chua_nho" class="nut-hoc-tiep">Chưa nhớ (Học tiếp)</button>
      <button type="submit" name="ket_qua" value="da_nho" class="nut-da-nho">Đã nhớ (Từ mới)</button>
    </form>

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
    function docTu() {
      var el = document.getElementById("tuAnh");
      if (!el) return;
      var chu = el.innerText;
      if ("speechSynthesis" in window) {
        window.speechSynthesis.cancel();
        var loi_noi = new SpeechSynthesisUtterance(chu);
        loi_noi.lang = "en-US";
        window.speechSynthesis.speak(loi_noi);
      }
    }
    function chamThePhatAm() {
      docTu();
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
    return danh_sach_tu, trang_thai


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

        tu_hien_tai = _lay_tu_theo_id_hoac_mac_dinh(danh_sach_tu, trang_thai)
        if "id" in tu_hien_tai:
            trang_thai["tu_hien_tai_id"] = tu_hien_tai["id"]

        tu, kha_nang, chu_ky = lay_tu_hien_tai(danh_sach_tu, trang_thai)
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
        for item in danh_sach_tu:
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

        so_da_on = sum(1 for item in danh_sach_tu if item.get("so_lan_on", 0) > 0)
        return render_template_string(
            GIAO_DIEN,
            tu=tu,
            kha_nang=kha_nang,
            chu_ky=chu_ky,
            so_da_on=so_da_on,
            tong_tu=len(danh_sach_tu),
            bang_xep_hang=bang_xep_hang,
            hinh_nen=trang_thai.get("hinh_nen", ""),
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
                so_da_on=0,
                tong_tu=len(danh_sach_tu),
                bang_xep_hang=[],
                hinh_nen=trang_thai.get("hinh_nen", ""),
            )
        return "Lỗi hiển thị dữ liệu từ vựng", 500


@app.route("/thao-tac", methods=["POST"])
def thao_tac():
    try:
        danh_sach_tu, trang_thai = _tai_tu_va_trang_thai()
        if danh_sach_tu:
            tu_truoc = _lay_tu_theo_id_hoac_mac_dinh(danh_sach_tu, trang_thai)
            id_truoc = tu_truoc.get("id")
            if id_truoc is not None:
                trang_thai["tu_hien_tai_id"] = id_truoc

            try:
                lay_tu_hien_tai(danh_sach_tu, trang_thai)
            except Exception as err:
                print(f"[CANH BAO lay_tu_hien_tai] {err}")

            ket_qua = request.form.get("ket_qua", "chua_nho")
            da_nho = ket_qua == "da_nho"

            try:
                cap_nhat_sau_thao_tac(danh_sach_tu, trang_thai, da_nho)
            except Exception as err:
                print(f"[CANH BAO cap_nhat_sau_thao_tac] {err}")

            if da_nho:
                _chuyen_tu_ke_tiep(danh_sach_tu, trang_thai)
            else:
                # Bấm "Chưa nhớ" -> giữ nguyên từ hiện tại để học tiếp
                if id_truoc is not None:
                    trang_thai["tu_hien_tai_id"] = id_truoc

            try:
                ghi_json(TEP_TU_VUNG, danh_sach_tu)
                ghi_json(TEP_TRANG_THAI, trang_thai)
            except Exception as err:
                print(f"[CANH BAO ghi_json] {err}")
    except Exception as err:
        print(f"[LOI THAO TAC] {err}")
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