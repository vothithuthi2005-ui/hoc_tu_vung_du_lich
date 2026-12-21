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


def load_data(file_path: str) -> list:
    if not file_path or not os.path.exists(file_path):
        return []
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and isinstance(data.get("words"), list):
            return data["words"]
    except Exception as err:
        print("Error loading vocabulary data:", err)
    return []


def save_data(file_path: str, word_list: list) -> None:
    if not file_path:
        return
    try:
        folder = os.path.dirname(file_path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(word_list, f, ensure_ascii=False, indent=2)
    except Exception as err:
        print("Error saving vocabulary data:", err)


def load_state(file_path: str | None = None) -> dict:
    default_state = {
        "selected_topic": "ALL",
        "current_word_id": None,
        "compact_mode": False,
        "bg_image": "/static/bg_default.jpg",
        "streak": 0,
        "total_reviews": 0,
    }
    if file_path and os.path.exists(file_path):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    default_state.update(data)
        except Exception as err:
            print("Error loading state:", err)
    return default_state


def save_state(file_path: str, state: dict) -> None:
    if not file_path:
        return
    try:
        folder = os.path.dirname(file_path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
    except Exception as err:
        print("Error saving state:", err)


def get_topic_list(word_list: list) -> list:
    topics = []
    for item in word_list or []:
        if not isinstance(item, dict):
            continue
        topic = (item.get("topic") or "General").strip()
        if topic and topic not in topics:
            topics.append(topic)
    return topics


def get_words_in_topic(word_list: list, topic: str | None) -> list:
    if not isinstance(word_list, list):
        return []
    t = (topic or "ALL").strip()
    if not t or t == "ALL":
        return [w for w in word_list if isinstance(w, dict)]
    return [
        w for w in word_list
        if isinstance(w, dict) and (w.get("topic") or "General").strip() == t
    ]


def get_word_by_id(word_list: list, word_id) -> dict | None:
    if word_id is None or not isinstance(word_list, list):
        return None
    for item in word_list:
        if isinstance(item, dict) and item.get("id") == word_id:
            return item
    return None


def _compute_retrievability(word: dict, now_ts: float) -> float:
    """
    Memory decay model: R(t) = exp(-delta_t / S_eff),
    where S_eff = max(0.25, S / (1 + 0.25 * (D - 1))).
    """
    s = float(word.get("stability", 1.0) or 1.0)
    d = float(word.get("difficulty", 1.0) or 1.0)
    s_eff = max(0.25, s / (1.0 + 0.25 * max(0.0, d - 1.0)))

    last_ts = _parse_iso(word.get("last_reviewed"))
    if last_ts is None:
        return 0.0 if not word.get("mastered") else 0.7

    delta_days = max(0.0, (now_ts - last_ts) / 86400.0)
    return math.exp(-delta_days / s_eff)


def get_current_word(word_list: list, state: dict) -> dict | None:
    topic = (state or {}).get("selected_topic", "ALL")
    filtered = get_words_in_topic(word_list, topic)
    if not filtered:
        return None

    current_id = (state or {}).get("current_word_id")
    if current_id is not None:
        for item in filtered:
            if item.get("id") == current_id:
                return item

    return filtered[0]


def create_new_word(
    word_list: list,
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
    for item in word_list or []:
        if isinstance(item, dict):
            try:
                max_id = max(max_id, int(item.get("id", 0)))
            except (TypeError, ValueError):
                pass

    new_word = {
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
    word_list.append(new_word)
    return new_word


def _pick_next_priority_word(filtered: list, current_id) -> int | None:
    if not filtered:
        return None
    if len(filtered) == 1:
        return filtered[0].get("id")

    now_ts = datetime.now(timezone.utc).timestamp()
    candidates = [w for w in filtered if w.get("id") != current_id] or filtered

    candidates.sort(
        key=lambda w: (
            1 if w.get("mastered") else 0,
            _compute_retrievability(w, now_ts),
            int(w.get("reps", 0) or 0),
            int(w.get("id", 0) or 0),
        )
    )
    return candidates[0].get("id")


def update_after_review(word_list: list, state: dict, remembered: bool) -> dict:
    if not isinstance(state, dict):
        state = load_state()

    word = get_current_word(word_list, state)
    topic = state.get("selected_topic", "ALL")
    filtered = get_words_in_topic(word_list, topic)

    state["total_reviews"] = int(state.get("total_reviews", 0) or 0) + 1

    if word is not None:
        s = float(word.get("stability", 1.0) or 1.0)
        d = float(word.get("difficulty", 1.0) or 1.0)
        reps = int(word.get("reps", 0) or 0)
        lapses = int(word.get("lapses", 0) or 0)

        if remembered:
            reps += 1
            s = round(min(365.0, s * 1.8 + 0.5), 2)
            d = round(max(1.0, d - 0.1), 2)
            word["mastered"] = True
            state["streak"] = int(state.get("streak", 0) or 0) + 1
            state["current_word_id"] = _pick_next_priority_word(filtered, word.get("id"))
        else:
            lapses += 1
            s = round(max(0.5, s * 0.5), 2)
            d = round(min(5.0, d + 0.3), 2)
            word["mastered"] = False
            state["streak"] = 0
            state["current_word_id"] = word.get("id")

        word["reps"] = reps
        word["lapses"] = lapses
        word["stability"] = s
        word["difficulty"] = d
        word["last_reviewed"] = _now_iso()

    return state


def get_stats(word_list: list, topic: str = "ALL") -> dict:
    filtered = get_words_in_topic(word_list, topic)
    total_words = len(filtered)
    mastered_count = sum(1 for w in filtered if w.get("mastered"))
    due_count = max(0, total_words - mastered_count)
    streak = max((int(w.get("reps", 0) or 0) for w in filtered if w.get("mastered")), default=0)
    return {
        "total_words": total_words,
        "mastered_count": mastered_count,
        "due_count": due_count,
        "streak": streak,
    }


def get_memory_metrics(word_list: list, topic: str = "ALL") -> dict:
    filtered = get_words_in_topic(word_list, topic)
    if not filtered:
        return {"avg_retention": 0.0, "mastery_rate": 0.0}
    now_ts = datetime.now(timezone.utc).timestamp()
    avg_r = sum(_compute_retrievability(w, now_ts) for w in filtered) / len(filtered)
    rate = sum(1 for w in filtered if w.get("mastered")) / len(filtered)
    return {
        "avg_retention": round(avg_r * 100, 1),
        "mastery_rate": round(rate * 100, 1),
    }


def compute_review_schedule(word_list: list, topic: str = "ALL") -> list:
    filtered = get_words_in_topic(word_list, topic)
    result = []
    for w in filtered:
        s = float(w.get("stability", 1.0) or 1.0)
        d = float(w.get("difficulty", 1.0) or 1.0)
        s_eff = max(0.25, s / (1.0 + 0.25 * max(0.0, d - 1.0)))
        suggested_days = round(max(0.25, -s_eff * math.log(0.8)), 2)
        result.append({"id": w.get("id"), "word": w.get("word"), "suggested_days": suggested_days})
    return result


def get_leaderboard(word_list: list) -> list:
    items = [w for w in (word_list or []) if isinstance(w, dict)]
    items.sort(
        key=lambda w: (
            int(w.get("reps", 0) or 0),
            float(w.get("stability", 1.0) or 1.0),
        ),
        reverse=True,
    )
    return items[:10]


def is_topic_completed(word_list: list, topic: str = "ALL") -> bool:
    filtered = get_words_in_topic(word_list, topic)
    if not filtered:
        return False
    return all(bool(w.get("mastered")) for w in filtered)


def reset_topic(word_list: list, state: dict, topic: str = "ALL") -> None:
    filtered = get_words_in_topic(word_list, topic)
    for w in filtered:
        w["mastered"] = False
        w["reps"] = 0
        w["lapses"] = 0
        w["stability"] = 1.0
        w["difficulty"] = 1.0
        w["last_reviewed"] = None

    if isinstance(state, dict) and filtered:
        state["current_word_id"] = filtered[0].get("id")
        state["streak"] = 0
