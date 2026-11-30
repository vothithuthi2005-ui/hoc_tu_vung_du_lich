import json
import math
from datetime import datetime


def thoi_diem_hien_tai():
    return datetime.now().timestamp()


def doc_json(duong_dan, mac_dinh):
    try:
        with open(duong_dan, "r", encoding="utf-8") as tep:
            return json.load(tep)
    except (FileNotFoundError, json.JSONDecodeError):
        return mac_dinh


def ghi_json(duong_dan, du_lieu):
    with open(duong_dan, "w", encoding="utf-8") as tep:
        json.dump(du_lieu, tep, ensure_ascii=False, indent=2)


def chuan_hoa_trang_thai(trang_thai):
    if not isinstance(trang_thai, dict):
        trang_thai = {}
    trang_thai.setdefault("tu_hien_tai_id", None)
    trang_thai.setdefault("lich_su", [])
    trang_thai.setdefault("hinh_nen", "")
    trang_thai.setdefault("che_do_man_hinh_khoa", False)
    return trang_thai


def tinh_kha_nang_nho(tu, moc_hien_tai):
    if tu["so_lan_on"] == 0 or tu["lan_on_gan_nhat"] is None:
        return 0.0
    so_ngay_troi_qua = max(0.0, (moc_hien_tai - tu["lan_on_gan_nhat"]) / 86400.0)
    do_ben_hieu_dung = max(0.2, tu["do_ben"] / max(0.5, tu.get("do_kho", 1.0)))
    xac_suat = math.exp(-so_ngay_troi_qua / do_ben_hieu_dung)
    return round(xac_suat, 4)


def tinh_chu_ky_ke_tiep(tu, nguong_nho=0.75):
    do_ben_hieu_dung = max(0.2, tu["do_ben"] / max(0.5, tu.get("do_kho", 1.0)))
    so_ngay = -do_ben_hieu_dung * math.log(nguong_nho)
    return round(max(0.1, so_ngay), 2)


def chon_tu_uu_tien(danh_sach_tu, moc_hien_tai, loai_tru_id=None):
    ung_vien = [t for t in danh_sach_tu if t["id"] != loai_tru_id]
    if not ung_vien:
        ung_vien = danh_sach_tu

    tu_chua_hoc = [t for t in ung_vien if t["so_lan_on"] == 0]
    if tu_chua_hoc:
        tu_chua_hoc.sort(key=lambda t: (t.get("do_kho", 1.0), t["id"]))
        return tu_chua_hoc[0]

    danh_sach_xep_hang = sorted(
        ung_vien,
        key=lambda t: (tinh_kha_nang_nho(t, moc_hien_tai), -t.get("do_kho", 1.0), t["id"]),
    )
    return danh_sach_xep_hang[0]


def lay_tu_hien_tai(danh_sach_tu, trang_thai):
    moc_hien_tai = thoi_diem_hien_tai()
    id_hien_tai = trang_thai.get("tu_hien_tai_id")

    if id_hien_tai is not None:
        for tu in danh_sach_tu:
            if tu["id"] == id_hien_tai:
                kha_nang = tinh_kha_nang_nho(tu, moc_hien_tai)
                chu_ky = tinh_chu_ky_ke_tiep(tu)
                return tu, kha_nang, chu_ky

    tu_moi = chon_tu_uu_tien(danh_sach_tu, moc_hien_tai)
    trang_thai["tu_hien_tai_id"] = tu_moi["id"]
    kha_nang = tinh_kha_nang_nho(tu_moi, moc_hien_tai)
    chu_ky = tinh_chu_ky_ke_tiep(tu_moi)
    return tu_moi, kha_nang, chu_ky


def cap_nhat_sau_thao_tac(danh_sach_tu, trang_thai, da_nho):
    moc_hien_tai = thoi_diem_hien_tai()
    id_hien_tai = trang_thai.get("tu_hien_tai_id")
    tu_dang_hoc = None

    for tu in danh_sach_tu:
        if tu["id"] == id_hien_tai:
            tu_dang_hoc = tu
            kha_nang_truoc = tinh_kha_nang_nho(tu, moc_hien_tai)
            tu["so_lan_on"] += 1
            if da_nho:
                tu["so_lan_dung"] += 1
                if tu["so_lan_on"] == 1:
                    tu["do_ben"] = 1.5
                else:
                    tu["do_ben"] = round(min(30.0, tu["do_ben"] * 1.8), 3)
            else:
                tu["so_lan_sai"] += 1
                tu["do_ben"] = round(max(0.3, tu["do_ben"] * 0.5), 3)

            tu["lan_on_gan_nhat"] = moc_hien_tai
            kha_nang_sau = tinh_kha_nang_nho(tu, moc_hien_tai)
            chu_ky_moi = tinh_chu_ky_ke_tiep(tu)

            trang_thai["lich_su"].append(
                {
                    "tu_id": tu["id"],
                    "tu": tu["tu"],
                    "da_nho": da_nho,
                    "chuyen_tu": bool(da_nho),
                    "kha_nang_truoc": kha_nang_truoc,
                    "kha_nang_sau": kha_nang_sau,
                    "do_ben_moi": tu["do_ben"],
                    "chu_ky_ke_tiep_ngay": chu_ky_moi,
                    "thoi_gian": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                }
            )
            break

    if da_nho:
        tu_tiep = chon_tu_uu_tien(danh_sach_tu, moc_hien_tai, loai_tru_id=id_hien_tai)
        trang_thai["tu_hien_tai_id"] = tu_tiep["id"]
        return tu_tiep

    trang_thai["tu_hien_tai_id"] = id_hien_tai
    return tu_dang_hoc