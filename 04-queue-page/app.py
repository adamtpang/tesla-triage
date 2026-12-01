"""Morning fault queue page.

    python -m streamlit run app.py

Shows the 300 overnight messages, safety urgent on top, each with its tag, fix path
and service slot. A paste box tags and places any new message. Logic lives in
queue_core.py; this file is only the page.

Look: near-black on white with one red accent and lots of space (inspired by tesla.com's
restraint), tonal status pills and bordered stat cards (from Panelo UI's dashboard
patterns, github.com/raycanvas-ai/paneloui, MIT). No Tesla logo, wordmark or fonts.
"""

from datetime import datetime
from html import escape

import pandas as pd
import streamlit as st

from queue_core import (ACCEPTANCE_CSV, MAX_SAFETY_WAIT_DAYS, QUEUE_DAY, days_out,
                        free_text_message, late_safety, load, load_called, load_everything,
                        parse_pasted, place, row_from_rules, save_called)

TAG_LABEL = {"safety_urgent": "Safety urgent", "soon": "Soon", "routine": "Routine"}
TONE = {  # tonal pills: soft fill, border, strong text
    "safety_urgent": ("#fdecec", "#f3b9bb", "#a3171d"),
    "soon": ("#fdf3e3", "#f1d29b", "#8a5a06"),
    "routine": ("#e9f5ee", "#b5dcc3", "#1f6b3f"),
}
FOCUS = "MSG-10309"

st.set_page_config(page_title="Morning fault queue", layout="wide")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stMarkdown, .stText, button, input, textarea { font-family: 'Inter', system-ui, sans-serif; }
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] { visibility: hidden; height: 0; }
.block-container { padding-top: 2.2rem; padding-bottom: 4rem; max-width: 1240px; }
h1, h2, h3 { font-family: 'Inter', system-ui, sans-serif; color: #171a20; letter-spacing: -0.01em; }
h2 { font-weight: 600; font-size: 1.45rem; margin-top: 2.6rem; }
.eyebrow { font-size: .72rem; font-weight: 600; letter-spacing: .14em; text-transform: uppercase; color: #c8262c; }
.hero h1 { font-size: 2.6rem; font-weight: 600; margin: .2rem 0 .35rem; line-height: 1.1; }
.hero p { color: #5c5e62; font-size: 1.05rem; margin: 0; max-width: 62ch; }
.kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin: 1.8rem 0 1rem; }
.kpi { border: 1px solid #e6e6e6; border-radius: 10px; padding: 18px 20px; background: #fff; }
.kpi .n { font-size: 2rem; font-weight: 600; color: #171a20; line-height: 1.1; font-variant-numeric: tabular-nums; }
.kpi .n.red { color: #c8262c; }
.kpi .l { font-size: .78rem; color: #5c5e62; margin-top: 6px; }
.banner { border: 1px solid #f3b9bb; background: #fdecec; color: #5a1013; border-radius: 10px; padding: 14px 18px; font-size: .95rem; line-height: 1.5; }
.banner b { color: #a3171d; }
.note { color: #5c5e62; font-size: .85rem; margin-top: .6rem; }
.pill { display: inline-block; padding: 3px 10px; border-radius: 999px; border: 1px solid; font-size: .78rem; font-weight: 600; }
.result { border: 1px solid #e6e6e6; border-radius: 12px; padding: 22px 24px; margin: 14px 0; background: #fff; }
.result .top { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
.result .id { font-size: 1.25rem; font-weight: 600; }
.result .grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin: 18px 0 14px; }
.result .cell .k { font-size: .75rem; color: #5c5e62; text-transform: uppercase; letter-spacing: .06em; }
.result .cell .v { font-size: 1.3rem; font-weight: 600; margin-top: 4px; }
.result .jump { background: #171a20; color: #fff; border-radius: 8px; padding: 12px 16px; font-size: 1rem; }
.result .jump b { color: #ff8a8e; }
.result .sub { color: #5c5e62; font-size: .85rem; margin-top: 12px; line-height: 1.5; }
.result .warn { color: #8a5a06; font-size: .9rem; margin-top: 10px; }
.stButton > button { border-radius: 6px; font-weight: 600; padding: .5rem 1.3rem; }
[data-testid="stMetricValue"] { font-weight: 600; }
@media (max-width: 760px) { .kpis, .result .grid { grid-template-columns: 1fr 1fr; } .hero h1 { font-size: 2rem; } }
</style>
""", unsafe_allow_html=True)


@st.cache_resource
def data():
    return load_everything()


rows, slots, base = data()
by_id = {r.msg.message_id: r for r in rows}


def when(booking) -> str:
    s = booking.slot
    if s is None:
        return "no slot left this week"
    return f"{s.slot_date:%a %d %b} {s.slot_start_time}"


def pill(tag: str) -> str:
    bg, border, fg = TONE[tag]
    return f'<span class="pill" style="background:{bg};border-color:{border};color:{fg}">{TAG_LABEL[tag]}</span>'


def tone_cell(value: str) -> str:
    for tag, label in TAG_LABEL.items():
        if value == label:
            bg, _, fg = TONE[tag]
            return f"background-color: {bg}; color: {fg}; font-weight: 600"
    return ""


def queue_frame() -> pd.DataFrame:
    out = []
    for mid, b in sorted(base.items(), key=lambda kv: kv[1].rank):
        r = by_id[mid]
        out.append({
            "rank": b.rank, "tag": TAG_LABEL[r.tag.value], "message": mid,
            "received": r.msg.received_at.replace("T", " "),
            "alert": r.msg.vehicle_alert_code, "subject": r.msg.message_subject,
            "fix path": r.fix_path.value.replace("_", " "),
            "slot": when(b), "slot type": b.slot.slot_type.replace("_", " ") if b.slot else "",
            "days out": days_out(b),
            "off the road": r.off_the_road, "severe wording": r.severe,
        })
    return pd.DataFrame(out)


def show_placement(p) -> None:
    r, b = p.row, p.booking
    safety_count = sum(1 for x in rows if x.tag.value == "safety_urgent")
    behind = p.total - b.rank
    jump = (f'<div class="jump">In arrival order this message would be answered last, '
            f'#{p.total} of {p.total}. Here it jumps ahead of <b>{behind} messages</b>.</div>'
            if behind else "")
    action = ""
    if r.tag.value == "safety_urgent":
        action = (f'<div class="sub"><b>Safety urgent:</b> placed ahead of every soon and routine message, '
                  f'among the {safety_count + 1} safety messages. Call the driver now, tell them not to '
                  f'drive, and time the tow to the slot.</div>')
        wait = days_out(b)
        if wait is None or wait > MAX_SAFETY_WAIT_DAYS:
            action += (f'<div class="warn">This safety car waits '
                       f'{wait if wait is not None else "past this week"} days for a bay. Not enough bays: '
                       f'ask for more capacity or a mobile inspection.</div>')
    why = "; ".join(r.evidence) if r.evidence else "no safety or soon rule matched, so it is routine"
    tiebreak = [t for t, on in (("car is off the road", r.off_the_road), ("severe wording", r.severe)) if on]
    st.markdown(f"""
<div class="result">
  <div class="top"><span class="id">{escape(r.msg.message_id)}</span>{pill(r.tag.value)}</div>
  <div class="grid">
    <div class="cell"><div class="k">Fix path</div><div class="v">{r.fix_path.value.replace("_", " ")}</div></div>
    <div class="cell"><div class="k">Service slot</div><div class="v">{when(b)}</div></div>
    <div class="cell"><div class="k">Place in queue</div><div class="v">{b.rank} of {p.total}</div></div>
  </div>
  {jump}
  {action}
  <div class="sub"><b>Why:</b> {escape(why)}</div>
  <div class="sub">Tiebreak inside its tag: {", ".join(tiebreak) or "not off the road, no severe wording"},
  received {r.msg.received_at.replace("T", " ")}. {p.pushed_later} existing bookings move later to make room.</div>
</div>""", unsafe_allow_html=True)


# ---------- header ----------
safety = sum(1 for r in rows if r.tag.value == "safety_urgent")
last_safety = max(b.slot.start for m, b in base.items() if by_id[m].tag.value == "safety_urgent")
booked = sum(b.slot is not None for b in base.values())
st.markdown(f"""
<div class="hero">
  <div class="eyebrow">Morning fault queue</div>
  <h1>Brake warnings first.</h1>
  <p>{len(rows)} overnight messages, sorted by how dangerous the fault is, with every car booked into a slot.</p>
</div>
<div class="kpis">
  <div class="kpi"><div class="n">{len(rows)}</div><div class="l">Overnight messages</div></div>
  <div class="kpi"><div class="n red">{safety}</div><div class="l">Safety urgent, all at the top</div></div>
  <div class="kpi"><div class="n">{booked} of {len(rows)}</div><div class="l">Booked this week</div></div>
  <div class="kpi"><div class="n">{last_safety[0]:%a} {last_safety[1]}</div><div class="l">Last safety car in a bay</div></div>
</div>""", unsafe_allow_html=True)

late = late_safety(rows, base)
if late:
    by_day = {}
    for m in late:
        b = base[m]
        key = f"{b.slot.slot_date:%a %d %b}" if b.slot else "no bay this week"
        by_day[key] = by_day.get(key, 0) + 1
    same_day = sum(1 for m, b in base.items() if by_id[m].tag.value == "safety_urgent"
                   and days_out(b) == 0)
    st.markdown(
        f'<div class="banner"><b>{len(late)} of {safety} safety urgent cars wait more than '
        f'{MAX_SAFETY_WAIT_DAYS} day for a bay</b> '
        f'({", ".join(f"{d}: {n}" for d, n in by_day.items())}). '
        f'{QUEUE_DAY:%A} has {same_day} bays for {safety} safety cars. These drivers are told not to '
        f'drive, so every extra day is a day without a car. Add bay capacity or send a mobile '
        f'technician to inspect the brake complaints first.</div>', unsafe_allow_html=True)
st.markdown('<div class="note">Order: safety urgent, then soon, then routine. Same tag: cars already off '
            'the road first, then severe wording (pedal to the floor, brake fluid, locking wheels, heavy '
            'steering), then oldest first. Hand-checked status is never used, it\'s the answer key.</div>',
            unsafe_allow_html=True)

# ---------- paste a message (the demo) ----------
st.header("Paste a message")
st.caption("Paste a row from the fault batch CSV (header optional, several rows OK), "
           "or just the message text.")
pasted = st.text_area("Message", height=140, label_visibility="collapsed",
                      placeholder="MSG-10309,2026-12-09T20:03,mobile_app,...  or  "
                                  "\"the pedal goes further down than it used to...\"")
code = st.text_input("Alert code (only for plain text)", value="NONE")
if st.button("Tag and place", type="primary") and pasted.strip():
    msgs, errors = parse_pasted(pasted)
    for e in errors:
        st.error(e)
    if len(msgs) == 1 and msgs[0].message_id == "MSG-99999":
        msgs = [free_text_message(pasted.strip(), datetime.now(), code.strip() or "NONE")]
    for m in msgs:
        try:
            show_placement(place(row_from_rules(m), rows, slots, base))
        except ValueError as e:
            st.error(str(e))

# ---------- call list ----------
st.header("Safety call list")
st.caption("Every safety urgent driver gets a phone call this morning: don't drive, a tow is "
           "coming, here's your slot. Tick a row once the call is done. Saved to "
           "output/called.json, so the whole team sees the same list.")
called = load_called()
call_rows = []
for mid, b in sorted(base.items(), key=lambda kv: kv[1].rank):
    r = by_id[mid]
    if r.tag.value != "safety_urgent":
        continue
    call_rows.append({"called": mid in called, "rank": b.rank, "message": mid,
                      "alert": r.msg.vehicle_alert_code, "subject": r.msg.message_subject,
                      "slot": when(b), "days out": days_out(b),
                      "off the road": r.off_the_road})
calls = pd.DataFrame(call_rows)
left, right = st.columns([3, 1])
left.metric("Still to call", f"{int((~calls['called']).sum())} of {len(calls)}")
hide = right.toggle("Hide called", value=False)
shown = calls[~calls["called"]] if hide else calls
edited = st.data_editor(shown, hide_index=True, width='stretch', height=320,
                        disabled=[c for c in calls.columns if c != "called"], key="calls")
new_called = (called - set(shown["message"])) | set(edited.loc[edited["called"], "message"])
if new_called != called:
    save_called(new_called)
    st.rerun()

# ---------- acceptance test ----------
st.header("Acceptance test")
if ACCEPTANCE_CSV.exists():
    accept, errs = load(ACCEPTANCE_CSV)
    results = []
    for m in accept:
        p = place(row_from_rules(m), rows, slots, base)
        tagged_safety = p.row.tag.value == "safety_urgent"
        results.append({
            "message": m.message_id, "subject": m.message_subject, "alert": m.vehicle_alert_code,
            "tag": TAG_LABEL[p.row.tag.value], "fix path": p.row.fix_path.value.replace("_", " "),
            "slot": when(p.booking), "place": f"{p.booking.rank} of {p.total}",
            "hand-checked safety": m.hand_checked_safety_fault,
            "match": tagged_safety == m.hand_checked_safety_fault,
        })
    df = pd.DataFrame(results)
    st.metric("Tags matching the hand check", f"{int(df['match'].sum())} of {len(df)}")
    if FOCUS in set(df["message"]):
        focus = next(m for m in accept if m.message_id == FOCUS)
        st.markdown(f"**The hidden brake message, {FOCUS}:** a thank-you note about a Tahoe "
                    "trip, no alert code, \"no rush at all\".")
        show_placement(place(row_from_rules(focus), rows, slots, base))
    st.dataframe(df.style.map(tone_cell, subset=["tag"]), hide_index=True, width='stretch')
else:
    st.info("Put the acceptance CSV at data/acceptance_test_messages.csv to run it here.")

# ---------- the queue ----------
st.header("The queue")
df = queue_frame()
pick = st.multiselect("Show", list(TAG_LABEL.values()), default=list(TAG_LABEL.values()))
view = df[df["tag"].isin(pick)]
st.dataframe(view.style.map(tone_cell, subset=["tag"]), hide_index=True, width='stretch', height=600)
