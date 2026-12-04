"""Build the static site for tesla-triage.vercel.app into site/.

    python scripts/build_site.py

The site is a read-only snapshot: the headline results, the morning queue as the page
orders it (message IDs, tags, fix paths, slots and subjects, no names or message text),
and the slide deck. Every number comes from the repo's data, the same way the deck does.
Streamlit can't run on Vercel, so the live page with the paste box stays local.

After building, the shared PostHog snippet is added with tools/analytics/posthog-rollout.mjs
from the Aether workspace, when it's there.
"""

from __future__ import annotations

import html
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
sys.path.insert(0, str(ROOT / "05-slides"))
sys.path.insert(0, str(ROOT / "04-queue-page"))

from build_deck import numbers  # noqa: E402
from queue_core import days_out, load_everything  # noqa: E402

REPO = "https://github.com/adamtpang/tesla-triage"
ROLLOUT = ROOT.parent.parent.parent / "tools/analytics/posthog-rollout.mjs"  # Aether/tools/...
LABEL = {"safety_urgent": "Safety urgent", "soon": "Soon", "routine": "Routine"}


def queue_rows() -> list[dict]:
    rows, _, base = load_everything()
    by_id = {r.msg.message_id: r for r in rows}
    out = []
    for mid, b in sorted(base.items(), key=lambda kv: kv[1].rank):
        r = by_id[mid]
        out.append({"rank": b.rank, "id": mid, "tag": r.tag.value,
                    "alert": r.msg.vehicle_alert_code, "subject": r.msg.message_subject,
                    "path": r.fix_path.value.replace("_", " "),
                    "slot": f"{b.slot.slot_date:%a %d %b} {b.slot.slot_start_time}",
                    "type": b.slot.slot_type.replace("_", " "), "days": days_out(b),
                    "offroad": r.off_the_road})
    return out


def page(d: dict, q: list[dict]) -> str:
    def esc(x):
        return html.escape(str(x))
    trs = "\n".join(
        f'<tr data-tag="{r["tag"]}"><td class="num">{r["rank"]}</td><td><span class="tag {r["tag"]}"><i></i>{LABEL[r["tag"]]}</span></td>'
        f'<td class="mono">{r["id"]}</td><td class="mono">{esc(r["alert"])}</td><td>{esc(r["subject"])}</td>'
        f'<td>{r["path"]}</td><td>{r["slot"]}</td><td>{r["type"]}</td>'
        f'<td>{"Yes" if r["offroad"] else ""}</td></tr>' for r in q)
    c = d["c10309"]
    first_day = d["by_day"][next(iter(d["by_day"]))]
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Service Triage: brake warnings first</title>
<meta name="description" content="A morning fault queue that puts unsafe cars first: {d['rules_caught']} of {d['hand']} hand-checked safety faults caught, all {d['n_safety']} safety messages at the top, every car booked. A work simulation project.">
<meta property="og:title" content="Service Triage: brake warnings first">
<meta property="og:description" content="The typical safety message sat #{d['fifo_median']} of {d['n']}. Now all {d['n_safety']} sit at the top.">
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><rect width='32' height='32' rx='4' fill='%23171a20'/><path d='M9 17l5 5 9-12' stroke='white' stroke-width='3' fill='none' stroke-linecap='round' stroke-linejoin='round'/></svg>">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap">
<style>
/* Laid out like an automaker's product page: a full-height dark hero with a centred headline and
   two buttons, a spec strip of large numbers, then quiet white sections. Medium-weight type,
   4px buttons, one blue action colour, red only for safety. No Tesla logo, wordmark or fonts;
   this is a simulation project and says so in the footer. */
:root{{--ink:#171a20;--body:#393c41;--muted:#5c5e62;--line:#e2e3e3;--soft:#f4f4f4;--bg:#fff;--blue:#3e6ae1;--red:#d0202b;--amber:#b7791f;--green:#12805c;
  --font:'Inter',system-ui,-apple-system,"Segoe UI",sans-serif}}
*{{box-sizing:border-box}} html{{scroll-behavior:smooth;scroll-padding-top:64px}}
body{{margin:0;background:var(--bg);color:var(--body);font-family:var(--font);font-size:14px;line-height:1.5;-webkit-font-smoothing:antialiased}}
a{{color:inherit}}
.nav{{position:absolute;inset:0 0 auto 0;height:56px;display:flex;align-items:center;justify-content:space-between;padding:0 max(20px,4vw);z-index:3;color:#fff}}
.nav .name{{font-weight:600;font-size:15px;letter-spacing:.02em;text-decoration:none}}
.nav ul{{display:flex;gap:4px;list-style:none;margin:0;padding:0}} .nav li a{{display:block;padding:6px 14px;border-radius:4px;font-weight:500;text-decoration:none}}
.nav li a:hover{{background:rgba(255,255,255,.14)}}
.hero{{position:relative;min-height:100svh;display:flex;flex-direction:column;justify-content:space-between;align-items:center;text-align:center;color:#fff;padding:120px 20px 0;
  background:radial-gradient(120% 70% at 50% 108%,#3a3f47 0%,#1b1e23 46%,#0b0c0e 100%)}}
.hero h1{{font-size:clamp(34px,5.2vw,56px);font-weight:500;letter-spacing:-.01em;line-height:1.1;margin:0 0 10px}}
.hero p{{font-size:clamp(15px,1.5vw,17px);color:rgba(255,255,255,.82);max-width:660px;margin:0 auto}}
.cta{{display:flex;gap:16px;justify-content:center;flex-wrap:wrap;margin-top:28px}}
.btn{{display:inline-flex;align-items:center;justify-content:center;min-width:200px;height:40px;padding:0 24px;border-radius:4px;font-weight:500;font-size:14px;text-decoration:none;transition:background .2s}}
.btn.primary{{background:var(--blue);color:#fff}} .btn.primary:hover{{background:#3457b1}}
.btn.light{{background:#f4f4f4;color:var(--body)}} .btn.light:hover{{background:#e2e3e3}}
.btn.grey{{background:var(--soft);color:var(--body)}} .btn.grey:hover{{background:#e2e3e3}}
.specs{{width:100%;max-width:1040px;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));padding:28px 0 44px}}
.spec{{padding:0 18px;border-left:1px solid rgba(255,255,255,.22)}} .spec:first-child{{border-left:0}}
.spec b{{display:block;font-size:clamp(24px,3vw,32px);font-weight:500;letter-spacing:-.01em;font-variant-numeric:tabular-nums}}
.spec span{{display:block;font-size:12.5px;color:rgba(255,255,255,.78);margin-top:4px}}
.wrap{{max-width:1180px;margin:0 auto;padding:0 max(20px,4vw)}}
section{{padding:72px 0 0}}
h2{{font-size:clamp(26px,3vw,34px);font-weight:500;color:var(--ink);margin:0 0 8px;letter-spacing:-.01em;text-align:center}}
.sub{{color:var(--muted);margin:0 auto 32px;max-width:680px;text-align:center}}
.notice{{display:flex;gap:14px;align-items:flex-start;max-width:900px;margin:40px auto 0;background:var(--soft);border-radius:8px;padding:18px 22px;color:var(--body)}}
.notice i{{flex:none;width:8px;height:8px;border-radius:50%;background:var(--red);margin-top:7px}} .notice b{{color:var(--ink);font-weight:600}}
.steps{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:20px}}
.step{{background:var(--soft);border-radius:8px;padding:26px 22px}} .step small{{display:block;color:var(--muted);font-weight:500;margin-bottom:22px}}
.step b{{display:block;color:var(--ink);font-size:17px;font-weight:500;margin-bottom:8px}} .step span{{color:var(--muted)}}
.dark{{background:#0b0c0e;color:#fff;text-align:center;padding:84px 20px;margin-top:72px}}
.dark h2{{color:#fff}} .dark p{{max-width:700px;margin:0 auto;color:rgba(255,255,255,.82);font-size:16px}} .dark .mono{{color:#fff}}
.seg{{display:flex;justify-content:center;margin:0 0 22px}} .seg div{{display:inline-flex;background:var(--soft);border-radius:4px;padding:3px;flex-wrap:wrap;justify-content:center}}
.seg button{{font:inherit;font-weight:500;color:var(--muted);background:none;border:0;border-radius:3px;height:34px;padding:0 20px;cursor:pointer}}
.seg button.on{{background:#fff;color:var(--ink);box-shadow:0 1px 3px rgba(0,0,0,.12)}}
.tablewrap{{overflow:auto;max-height:640px;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}}
table{{border-collapse:collapse;width:100%}} th,td{{padding:13px 14px;text-align:left;border-bottom:1px solid var(--line);white-space:nowrap}}
tr:last-child td{{border-bottom:0}}
th{{position:sticky;top:0;background:#fff;font-size:12px;font-weight:500;color:var(--muted);box-shadow:0 1px 0 var(--line)}}
td{{color:var(--body)}} td.num{{color:var(--muted);font-variant-numeric:tabular-nums}} td:nth-child(5){{white-space:normal;min-width:240px;color:var(--ink)}}
.mono{{font-family:ui-monospace,Consolas,monospace;font-size:13px}}
.tag{{display:inline-flex;align-items:center;gap:8px;font-weight:500;color:var(--ink)}} .tag i{{width:8px;height:8px;border-radius:50%}}
.tag.safety_urgent i{{background:var(--red)}} .tag.soon i{{background:var(--amber)}} .tag.routine i{{background:var(--green)}}
footer{{text-align:center;color:var(--muted);font-size:12px;padding:64px 20px 56px;max-width:760px;margin:0 auto}} footer nav{{display:flex;gap:22px;justify-content:center;flex-wrap:wrap;margin-bottom:14px;font-weight:500}}
footer nav a{{text-decoration:none}} footer nav a:hover{{text-decoration:underline}}
:focus-visible{{outline:2px solid var(--blue);outline-offset:2px}}
@media (max-width:860px){{.steps{{grid-template-columns:1fr 1fr}} .specs{{grid-template-columns:1fr 1fr;row-gap:22px}} .spec:nth-child(3){{border-left:0}} .nav ul li:not(:last-child){{display:none}}}}
@media (max-width:520px){{.steps{{grid-template-columns:1fr}} .btn{{min-width:0;width:100%}} .cta{{flex-direction:column;width:100%;max-width:340px;margin-left:auto;margin-right:auto}}}}
</style>
</head>
<body>
<div class="nav">
  <a class="name" href="#top">Service Triage</a>
  <ul><li><a href="#queue">Queue</a></li><li><a href="#how">How it works</a></li><li><a href="deck.html">Slides</a></li><li><a href="{REPO}">GitHub</a></li></ul>
</div>
<header class="hero" id="top">
  <div>
    <h1>Brake warnings first</h1>
    <p>Overnight fault messages were answered in arrival order, so the typical safety message sat #{d['fifo_median']} of {d['n']}, and {d['behind_wiper']} of {d['n_safety']} had a wiper question ahead of them. This queue puts all {d['n_safety']} at the top and books every car into a slot.</p>
    <div class="cta"><a class="btn primary" href="#queue">View the Queue</a><a class="btn light" href="deck.html">View the Slides</a></div>
  </div>
  <div class="specs">
    <div class="spec"><b>#1 to #{d['page_last_safety_rank']}</b><span>where the {d['n_safety']} safety messages sit, up from a typical #{d['fifo_median']}</span></div>
    <div class="spec"><b>{d['rules_caught']} of {d['hand']}</b><span>hand-checked safety faults caught ({d['alert_only']} with alert codes alone)</span></div>
    <div class="spec"><b>{d['acc_match']} of {d['acc_n']}</b><span>acceptance test messages with the right safety call</span></div>
    <div class="spec"><b>{d['booked']} of {d['n']}</b><span>messages booked into a slot this week</span></div>
  </div>
</header>

<div class="wrap">
  <div class="notice"><i></i><div><b>{d['late']} of {d['n_safety']} safety urgent cars still wait more than a day for a bay.</b> Monday has {first_day['safety_urgent']} bays for {d['n_safety']} safety cars. The queue already moved the last safety car from {d['bays_before']['last_safety']} to {d['bays_after']['last_safety']}; the ask is more bays early in the week.</div></div>

  <section id="how">
    <h2>How it works</h2>
    <p class="sub">Four stages, each built on the one before. Python, Pydantic, a free OpenRouter model, tool calling and Streamlit, built with Claude Code.</p>
    <div class="steps">
      <div class="step"><small>01</small><b>Urgency rules</b><span>Three tags, four fix paths, and a hidden rule: any brake, pedal or steering symptom is safety urgent, even with no alert and a calm tone.</span></div>
      <div class="step"><small>02</small><b>Classify</b><span>A free model tags all {d['n']} messages. Pydantic checks every answer, and the rules can only raise a tag. {d['agree']} of {d['n']} agree.</span></div>
      <div class="step"><small>03</small><b>Book slots</b><span>The model books through a tool that enforces the slot rules. No bay goes to a lower tag while a safety car waits.</span></div>
      <div class="step"><small>04</small><b>Queue page</b><span>Safety on top, a paste box for new messages, a call list, and a warning when bays run out.</span></div>
    </div>
  </section>
</div>

<div class="dark">
  <h2>The calm one goes first</h2>
  <p><span class="mono">{c['id']}</span> is a thank-you note about a road trip, with no alert code and "no rush at all". It mentions the pedal going further down than it used to. It's tagged safety urgent: {c['path']}, {c['slot']}, ahead of every angry wiper and touchscreen message.</p>
</div>

<div class="wrap">
  <section id="queue">
    <h2>The queue</h2>
    <p class="sub">All {d['n']} overnight messages in the order the page puts them, with each booked slot. A read-only snapshot. The live page with the paste box runs locally with Streamlit.</p>
    <div class="seg"><div id="filters">
      <button class="on" data-f="all">All {d['n']}</button><button data-f="safety_urgent">Safety urgent</button><button data-f="soon">Soon</button><button data-f="routine">Routine</button>
    </div></div>
    <div class="tablewrap"><table>
    <thead><tr><th>#</th><th>Tag</th><th>Message</th><th>Alert</th><th>Subject</th><th>Fix path</th><th>Slot</th><th>Slot type</th><th>Off the road</th></tr></thead>
    <tbody id="q">
{trs}
    </tbody></table></div>
    <div class="cta"><a class="btn grey" href="deck.pdf">Slides (PDF)</a><a class="btn grey" href="{REPO}">Code on GitHub</a></div>
  </section>
</div>

<footer>
  <nav><a href="#queue">Queue</a><a href="#how">How it works</a><a href="deck.html">Slides</a><a href="{REPO}">Source</a></nav>
  Built for a 0.university work simulation. The data is simulated. This is an independent portfolio project: it isn't made by, affiliated with or endorsed by Tesla. No customer names or message text are published.
</footer>
<script>
document.getElementById('filters').addEventListener('click',function(e){{
  var b=e.target.closest('button'); if(!b) return;
  this.querySelectorAll('button').forEach(function(x){{x.classList.toggle('on',x===b)}});
  var f=b.dataset.f; document.querySelectorAll('#q tr').forEach(function(tr){{tr.style.display=(f==='all'||tr.dataset.tag===f)?'':'none'}});
}});
</script>
</body>
</html>
"""


def main() -> int:
    d = numbers()
    q = queue_rows()
    if SITE.exists():
        for f in SITE.iterdir():
            if f.name != ".vercel":
                shutil.rmtree(f) if f.is_dir() else f.unlink()
    SITE.mkdir(exist_ok=True)
    (SITE / "index.html").write_text(page(d, q), encoding="utf-8")
    shutil.copy(ROOT / "05-slides/deck.html", SITE / "deck.html")
    shutil.copy(ROOT / "05-slides/deck.pdf", SITE / "deck.pdf")
    (SITE / "vercel.json").write_text(json.dumps({"cleanUrls": True}, indent=2) + "\n", encoding="utf-8")
    if ROLLOUT.exists():
        subprocess.run(["node", str(ROLLOUT), "--apply", str(SITE)], check=True, capture_output=True)
        print("added the PostHog snippet")
    print(f"built {SITE} with {len(q)} queue rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
