import os
import json
import math
from datetime import datetime, timezone


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_iso(ts: str | None) -> float | None:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except Exception:
        return None


def tai_du_lieu(duong_dan: str) -> list:
    if not duong_dan or not os.path.exists(duong_dan):
        return []
    try:
        with open(duong_dan, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and isinstance(data.get("words"), list):
            return data["words"]
    except Exception as err:
        print("Loi tai du lieu tu vung:", err)
    return []


def luu_du_lieu(duong_dan: str, danh_sach_tu: list) -> None:
    if not duong_dan:
        return
    try:
        thu_muc = os.path.dirname(duong_dan)
        if thu_muc:
            os.makedirs(thu_muc, exist_ok=True)
        with open(duong_dan, "w", encoding="utf-8") as f:
            json.dump(danh_sach_tu, f, ensure_ascii=False, indent=2)
    except Exception as err:
        print("Loi luu du lieu tu vung:", err)


def tai_trang_thai(duong_dan: str | None = None) -> dict:
    mac_dinh = {
        "chu_de_dang_chon": "ALL",
        "tu_hien_tai_id": None,
        "che_do_gon": False,
        "anh_nen": "/static/bg_default.jpg",
        "chuoi_dung": 0,
        "tong_luot_on": 0,
    }
    if duong_dan and os.path.exists(duong_dan):
        try:
            with open(duong_dan, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    mac_dinh.update(data)
        except Exception as err:
            print("Loi tai trang thai:", err)
    return mac_dinh


def luu_trang_thai(duong_dan: str, trang_thai: dict) -> None:
    if not duong_dan:
        return
    try:
        thu_muc = os.path.dirname(duong_dan)
        if thu_muc:
            os.makedirs(thu_muc, exist_ok=True)
        with open(duong_dan, "w", encoding="utf-8") as f:
            json.dump(trang_thai, f, ensure_ascii=False, indent=2)
    except Exception as err:
        print("Loi luu trang thai:", err)


def lay_danh_sach_chu_de(danh_sach_tu: list) -> list:
    ds = []
    for tu in danh_sach_tu or []:
        if not isinstance(tu, dict):
            continue
        cd = (tu.get("topic") or "General").strip()
        if cd and cd not in ds:
            ds.append(cd)
    return ds


def lay_tu_trong_chu_de(danh_sach_tu: list, chu_de: str | None) -> list:
    if not isinstance(danh_sach_tu, list):
        return []
    cd = (chu_de or "ALL").strip()
    if not cd or cd == "ALL":
        return [t for t in danh_sach_tu if isinstance(t, dict)]
    return [
        t for t in danh_sach_tu
        if isinstance(t, dict) and (t.get("topic") or "General").strip() == cd
    ]


def lay_tu_theo_id(danh_sach_tu: list, word_id) -> dict | None:
    if word_id is None or not isinstance(danh_sach_tu, list):
        return None
    for tu in danh_sach_tu:
        if isinstance(tu, dict) and tu.get("id") == word_id:
            return tu
    return None


def _tinh_do_nho_hien_tai(tu: dict, now_ts: float) -> float:
    """
    Mo hinh suy giam tri nho R(t) = exp(-delta_t / S_eff),
    trong do S_eff = max(0.25, S / (1 + 0.25 * (D - 1))).
    """
    s = float(tu.get("stability", 1.0) or 1.0)
    d = float(tu.get("difficulty", 1.0) or 1.0)
    s_eff = max(0.25, s / (1.0 + 0.25 * max(0.0, d - 1.0)))

    last_ts = _parse_iso(tu.get("last_reviewed"))
    if last_ts is None:
        return 0.0 if not tu.get("mastered") else 0.7

    delta_days = max(0.0, (now_ts - last_ts) / 86400.0)
    return math.exp(-delta_days / s_eff)


def lay_tu_hien_tai(danh_sach_tu: list, trang_thai: dict) -> dict | None:
    chu_de = (trang_thai or {}).get("chu_de_dang_chon", "ALL")
    ds_loc = lay_tu_trong_chu_de(danh_sach_tu, chu_de)
    if not ds_loc:
        return None

    hien_tai_id = (trang_thai or {}).get("tu_hien_tai_id")
    if hien_tai_id is not None:
        for tu in ds_loc:
            if tu.get("id") == hien_tai_id:
                return tu

    return ds_loc[0]


def tao_tu_moi(
    danh_sach_tu: list,
    word: str,
    meaning: str,
    topic: str = "General",
    example: str = "",
    example_vi: str = "",
    ipa: str = "",
    pos: str = "",
    level: str = "",
) -> dict:
    max_id = 0
    for tu in danh_sach_tu or []:
        if isinstance(tu, dict):
            try:
                max_id = max(max_id, int(tu.get("id", 0)))
            except (TypeError, ValueError):
                pass

    tu_moi = {
        "id": max_id + 1,
        "word": (word or "").strip(),
        "meaning": (meaning or "").strip(),
        "topic": (topic or "General").strip() or "General",
        "example": (example or "").strip(),
        "example_vi": (example_vi or "").strip(),
        "ipa": (ipa or "").strip(),
        "pos": (pos or "").strip(),
        "level": (level or "").strip(),
        "mastered": False,
        "reps": 0,
        "lapses": 0,
        "stability": 1.0,
        "difficulty": 1.0,
        "last_reviewed": None,
    }
    danh_sach_tu.append(tu_moi)
    return tu_moi


def _chon_tu_uu_tien_tiep_theo(ds_loc: list, current_id) -> int | None:
    if not ds_loc:
        return None
    if len(ds_loc) == 1:
        return ds_loc[0].get("id")

    now_ts = datetime.now(timezone.utc).timestamp()
    ung_vien = [t for t in ds_loc if t.get("id") != current_id] or ds_loc

    # Uu tien tu chua thuoc / do nho thap nhat
    ung_vien.sort(
        key=lambda t: (
            1 if t.get("mastered") else 0,
            _tinh_do_nho_hien_tai(t, now_ts),
            int(t.get("reps", 0) or 0),
            int(t.get("id", 0) or 0),
        )
    )
    return ung_vien[0].get("id")


def cap_nhat_sau_thao_tac(danh_sach_tu: list, trang_thai: dict, da_nho: bool) -> dict:
    if not isinstance(trang_thai, dict):
        trang_thai = tai_trang_thai()

    tu = lay_tu_hien_tai(danh_sach_tu, trang_thai)
    chu_de = trang_thai.get("chu_de_dang_chon", "ALL")
    ds_loc = lay_tu_trong_chu_de(danh_sach_tu, chu_de)

    trang_thai["tong_luot_on"] = int(trang_thai.get("tong_luot_on", 0) or 0) + 1

    if tu is not None:
        s = float(tu.get("stability", 1.0) or 1.0)
        d = float(tu.get("difficulty", 1.0) or 1.0)
        reps = int(tu.get("reps", 0) or 0)
        lapses = int(tu.get("lapses", 0) or 0)

        if da_nho:
            reps += 1
            s = round(min(365.0, s * 1.8 + 0.5), 2)
            d = round(max(1.0, d - 0.1), 2)
            tu["mastered"] = True
            trang_thai["chuoi_dung"] = int(trang_thai.get("chuoi_dung", 0) or 0) + 1
            trang_thai["tu_hien_tai_id"] = _chon_tu_uu_tien_tiep_theo(ds_loc, tu.get("id"))
        else:
            lapses += 1
            s = round(max(0.5, s * 0.5), 2)
            d = round(min(5.0, d + 0.3), 2)
            tu["mastered"] = False
            trang_thai["chuoi_dung"] = 0
            trang_thai["tu_hien_tai_id"] = tu.get("id")

        tu["reps"] = reps
        tu["lapses"] = lapses
        tu["stability"] = s
        tu["difficulty"] = d
        tu["last_reviewed"] = _now_iso()

    return trang_thai


def lay_thong_ke(danh_sach_tu: list, chu_de: str = "ALL") -> dict:
    ds_loc = lay_tu_trong_chu_de(danh_sach_tu, chu_de)
    tong_so_tu = len(ds_loc)
    da_thuoc = sum(1 for t in ds_loc if t.get("mastered"))
    can_on = max(0, tong_so_tu - da_thuoc)
    chuoi_dung = max((int(t.get("reps", 0) or 0) for t in ds_loc if t.get("mastered")), default=0)
    return {
        "tong_so_tu": tong_so_tu,
        "da_thuoc": da_thuoc,
        "can_on": can_on,
        "chuoi_dung": chuoi_dung,
    }


def lay_tinh_kha_nang(danh_sach_tu: list, chu_de: str = "ALL") -> dict:
    ds_loc = lay_tu_trong_chu_de(danh_sach_tu, chu_de)
    if not ds_loc:
        return {"do_nho_trung_binh": 0.0, "ty_le_thuoc": 0.0}
    now_ts = datetime.now(timezone.utc).timestamp()
    avg_r = sum(_tinh_do_nho_hien_tai(t, now_ts) for t in ds_loc) / len(ds_loc)
    ty_le = sum(1 for t in ds_loc if t.get("mastered")) / len(ds_loc)
    return {
        "do_nho_trung_binh": round(avg_r * 100, 1),
        "ty_le_thuoc": round(ty_le * 100, 1),
    }


def tinh_chu_ky_on_tap(danh_sach_tu: list, chu_de: str = "ALL") -> list:
    ds_loc = lay_tu_trong_chu_de(danh_sach_tu, chu_de)
    ket_qua = []
    for t in ds_loc:
        s = float(t.get("stability", 1.0) or 1.0)
        d = float(t.get("difficulty", 1.0) or 1.0)
        s_eff = max(0.25, s / (1.0 + 0.25 * max(0.0, d - 1.0)))
        # Khoang cach on toi uu khi R ~ 0.8 -> delta_t = -s_eff * ln(0.8)
        goi_y_ngay = round(max(0.25, -s_eff * math.log(0.8)), 2)
        ket_qua.append({"id": t.get("id"), "word": t.get("word"), "goi_y_ngay": goi_y_ngay})
    return ket_qua


def lay_bang_xep_hang(danh_sach_tu: list) -> list:
    ds = [t for t in (danh_sach_tu or []) if isinstance(t, dict)]
    ds.sort(
        key=lambda t: (
            int(t.get("reps", 0) or 0),
            float(t.get("stability", 1.0) or 1.0),
        ),
        reverse=True,
    )
    return ds[:10]


def kiem_tra_hoan_thanh_chu_de(danh_sach_tu: list, chu_de: str = "ALL") -> bool:
    ds_loc = lay_tu_trong_chu_de(danh_sach_tu, chu_de)
    if not ds_loc:
        return False
    return all(bool(t.get("mastered")) for t in ds_loc)


def dat_lai_chu_de(danh_sach_tu: list, trang_thai: dict, chu_de: str = "ALL") -> None:
    ds_loc = lay_tu_trong_chu_de(danh_sach_tu, chu_de)
    for t in ds_loc:
        t["mastered"] = False
        t["reps"] = 0
        t["lapses"] = 0
        t["stability"] = 1.0
        t["difficulty"] = 1.0
        t["last_reviewed"] = None

    if isinstance(trang_thai, dict) and ds_loc:
        trang_thai["tu_hien_tai_id"] = ds_loc[0].get("id")
        trang_thai["chuoi_dung"] = 0
