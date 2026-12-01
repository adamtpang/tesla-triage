"""Build the Morning fault queue slide deck from the repo's own data.

    python build_deck.py

Every number on a slide is computed here from the stage 01 to 04 data and results,
then written into deck.html (a self-contained deck, arrow keys to move) and deck.pdf.
"""

from __future__ import annotations

import base64
import csv
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "04-queue-page"))

from queue_core import (ACCEPTANCE_CSV, SLOT_RULES, late_safety, load, load_everything,  # noqa: E402
                        place, row_from_rules)
from safety_check import CALM  # noqa: E402  (stage 03, on the path via queue_core)
from triage import looks_cut_off, vin_conflicts  # noqa: E402  (stage 01)

SAFETY_CODES = ("BRK", "ABS", "ESP", "EPAS")


def bays_by_day(book: dict, tag: dict) -> dict:
    """Service center bay bookings per day, split by tag."""
    out = defaultdict(Counter)
    for m, slot in book.items():
        if slot.slot_type == "service_center_bay":
            out[str(slot.slot_date)][tag[m]] += 1
    return {d: dict(c) for d, c in sorted(out.items())}


def arrival_order_schedule(rows, slots) -> dict:
    """Before: book every message in arrival order into the earliest open slot its fix path
    allows (same slot rules, no safety priority). This is first come, first served."""
    free = sorted(slots, key=lambda x: (x.slot_date, x.slot_start_time, x.slot_id))
    taken, book = set(), {}
    for r in sorted(rows, key=lambda r: (r.msg.received_at, r.msg.message_id)):
        for kind in SLOT_RULES.path_slot_types[r.fix_path]:
            slot = next((x for x in free if x.slot_id not in taken and x.slot_type == kind), None)
            if slot:
                taken.add(slot.slot_id)
                book[r.msg.message_id] = slot
                break
    return book


def numbers() -> dict:
    rows, slots, base = load_everything()
    tag = {r.msg.message_id: r.tag.value for r in rows}

    # Before: first come, first served, in arrival order.
    fifo = sorted(rows, key=lambda r: (r.msg.received_at, r.msg.message_id))
    pos = {r.msg.message_id: i for i, r in enumerate(fifo, 1)}
    safety = [m for m, t in tag.items() if t == "safety_urgent"]
    fifo_pos = sorted(pos[m] for m in safety)
    others_ahead = [sum(1 for x, t in tag.items() if t != "safety_urgent" and pos[x] < pos[m])
                    for m in safety]
    wipers = [r.msg.message_id for r in rows if r.msg.vehicle_alert_code.startswith("WIP")]
    behind_wiper = sum(1 for m in safety if any(pos[w] < pos[m] for w in wipers))

    # After: the queue page order.
    page = sorted(base, key=lambda m: base[m].rank)

    hand = [r for r in rows if r.msg.hand_checked_safety_fault]
    alert_only = sum(r.msg.vehicle_alert_code.split("_")[0] in SAFETY_CODES for r in hand)
    none_code = sum(r.msg.vehicle_alert_code.upper() == "NONE" for r in hand)

    summary02 = json.loads((ROOT / "02-classify-messages/results/summary.json").read_text(encoding="utf-8"))
    summary03 = json.loads((ROOT / "03-book-slots/results/summary.json").read_text(encoding="utf-8"))

    # Stage 03: the model-booked schedule and the safety check against the 60.
    with (ROOT / "03-book-slots/results/schedule.csv").open(encoding="utf-8") as f:
        sched = {r["message_id"]: r for r in csv.DictReader(f)}
    hand_ids = [r.msg.message_id for r in hand]
    hand_days = sorted(sched[m]["slot_date"] for m in hand_ids)
    calm = [r for r in hand if CALM.search(f"{r.msg.message_subject}. {r.msg.message_text}")]
    none_rows = [r for r in hand if r.msg.vehicle_alert_code.upper() == "NONE"]

    # Bays before (arrival order) and after (the queue).
    before = arrival_order_schedule(rows, slots)
    after = {m: b.slot for m, b in base.items()}

    def bay_facts(book):
        saf = [book[m] for m in safety]
        last = max((x.slot_date, x.slot_start_time) for x in saf)
        return {"by_day": bays_by_day(book, tag),
                "last_safety": f"{last[0]:%A} {last[1]}",
                "late": sum((x.slot_date - SLOT_RULES.same_day).days > 1 for x in saf),
                "monday_other": sum(1 for m, x in book.items() if tag[m] != "safety_urgent"
                                    and x.slot_type == "service_center_bay" and x.slot_date == SLOT_RULES.same_day),
                "bays_before_last_safety_other": sum(1 for m, x in book.items() if tag[m] != "safety_urgent"
                                                     and x.slot_type == "service_center_bay"
                                                     and (x.slot_date, x.slot_start_time) < last)}

    accept, _ = load(ACCEPTANCE_CSV)
    acc = {m.message_id: place(row_from_rules(m), rows, slots, base) for m in accept}
    acc_match = sum((p.row.tag.value == "safety_urgent") == p.row.msg.hand_checked_safety_fault
                    for p in acc.values())

    def card(mid):
        p = acc[mid]
        s = p.booking.slot
        return {"id": mid, "subject": p.row.msg.message_subject, "tag": p.row.tag.value,
                "path": p.row.fix_path.value.replace("_", " "), "rank": p.booking.rank,
                "slot": f"{s.slot_date:%a %d %b} {s.slot_start_time}"}

    return {
        "n": len(rows), "n_safety": len(safety),
        "fifo_tags": [tag[r.msg.message_id] for r in fifo],
        "page_tags": [tag[m] for m in page],
        "fifo_median": int(statistics.median(fifo_pos)), "fifo_worst": max(fifo_pos),
        "fifo_outside": sum(p > len(safety) for p in fifo_pos),
        "others_ahead_avg": round(statistics.mean(others_ahead)), "others_ahead_max": max(others_ahead),
        "behind_wiper": behind_wiper,
        "page_last_safety_rank": max(base[m].rank for m in safety),
        "hand": len(hand), "alert_only": alert_only, "none_code": none_code,
        "rules_caught": sum(tag[r.msg.message_id] == "safety_urgent" for r in hand),
        "model_caught": summary02["caught_by_model_alone"],
        "summary02": summary02,
        "booked": sum(b.slot is not None for b in base.values()),
        "by_day": summary03["bookings_by_day"],
        "checks_passed": sum(summary03["checks"].values()), "checks": len(summary03["checks"]),
        "late": len(late_safety(rows, base)),
        "paths": summary02["fix_paths"], "agree": summary02["model_and_rules_agree"],
        "raised": summary02["raised_by_backstop"], "more_cautious": summary02["model_more_cautious_than_rules"],
        "booked_model": summary03["booked_by"].get("model", 0),
        "booked_fallback": summary03["booked_by"].get("fallback", 0),
        "callbacks": summary03["remote_fix_overflow_to_callback"],
        "hand_monday": summary03["hand_checked_in_monday_tier"],
        "hand_last_day": hand_days[-1],
        "hand_in_bay": sum(sched[m]["slot_type"] == "service_center_bay" for m in hand_ids),
        "none_caught": sum(tag[r.msg.message_id] == "safety_urgent" for r in none_rows),
        "calm_n": len(calm), "calm_caught": sum(tag[r.msg.message_id] == "safety_urgent" for r in calm),
        "unchecked": len(safety) - len(hand),
        "cut_off": sum(looks_cut_off(r.msg.message_text) for r in rows),
        "cut_off_safety": sum(looks_cut_off(r.msg.message_text) and r.tag.value == "safety_urgent" for r in rows),
        "none_all": sum(r.msg.vehicle_alert_code.upper() == "NONE" for r in rows),
        "vin_conflicts": len(vin_conflicts([r.msg for r in rows])),
        "bays_before": bay_facts(before), "bays_after": bay_facts(after),
        "acc_n": len(accept), "acc_match": acc_match,
        "c10309": card("MSG-10309"), "c10301": card("MSG-10301"), "c10305": card("MSG-10305"),
    }


def img(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def main() -> int:
    data = numbers()
    print(json.dumps({k: v for k, v in data.items() if not k.endswith("_tags") and k != "summary02"}, indent=1))
    html = (HERE / "deck_template.html").read_text(encoding="utf-8")
    html = (html.replace("/*DATA*/null", json.dumps(data))
                .replace("{{IMG_TOP}}", img(ROOT / "04-queue-page/screenshots/queue-top.png"))
                .replace("{{IMG_10309}}", img(ROOT / "04-queue-page/screenshots/msg-10309.png")))
    out = HERE / "deck.html"
    out.write_text(html, encoding="utf-8")
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch(channel="msedge")
            pg = b.new_page(viewport={"width": 1600, "height": 900})
            pg.goto(out.as_uri() + "?print")
            pg.wait_for_timeout(800)
            pg.pdf(path=str(HERE / "deck.pdf"), width="1600px", height="900px",
                   print_background=True, margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
            b.close()
        print("wrote deck.html and deck.pdf")
    except ImportError:
        print("wrote deck.html (install playwright for deck.pdf)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
