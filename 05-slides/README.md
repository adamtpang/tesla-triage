# Slides: the Morning fault queue

A 9-slide deck for the service team: the problem, the tools, what was built, the results, and what's next.

**[deck.pdf](deck.pdf)** (opens on GitHub) · [deck.html](deck.html) (download and open in a browser, arrow keys to move)

```bash
python build_deck.py
```

Every number on the slides is computed by `build_deck.py` from the repo's own data and results (stages 01 to 04), then written into `deck_template.html`. Nothing is typed in by hand, so the deck can't drift from the code. It needs the gitignored simulation data. The PDF is printed with Playwright and Microsoft Edge.

## Storyboard

| # | Slide | Headline (say the number out loud) |
| --- | --- | --- |
| 0 | Cover | Brake warnings first: #160 to the top 105, 60 of 60 caught, last safety car Saturday to Thursday |
| 1 | The problem | In arrival order, the typical safety message sat #160 of 300, and 101 of 105 had a wiper question ahead |
| 2 | Why it is hard | Warning lights alone catch 23 of 60 real safety faults. Reading the words catches all 60 |
| 3 | The urgency rules | Three tags, set by the fault, never the tone. The safety test: can it stop the car braking, steering or staying stable? |
| 4 | How it works | Rules first, then AI tags all 300 messages and books every car, and code enforces the rules |
| 5 | Live demo | A calm note about a soft brake pedal jumps ahead of 195 messages |
| 6 | The bays | Before, 78 routine cars got a bay ahead of the last safety car. Now none do |
| 7 | Proof | 60 of 60 hand-checked safety faults caught. Zero missed |
| 8 | The ask | 24 Monday bays for 105 safety cars is the limit: more bays early in the week |

One story: the problem (1 to 2), how it works (3 to 4), the demo (5), what changes in the garage (6), the proof (7) and the ask (8). Every headline carries the slide's key number, so what is said out loud matches what is on screen. The before and after bays compare the same 300 messages booked in arrival order against the queue, under the same slot rules.

## Key insights to highlight

1. **Brake warnings now sit at the top of the queue.** In arrival order, 101 of 105 safety messages had a wiper message ahead of them, and the typical one sat #160. On the page, all 105 are at #1 to #105.
2. **Most real safety faults have no dashboard alert.** 37 of the 60 hand-checked faults had alert code `NONE`. Reading the driver's words is what catches them: 60 of 60.
3. **Tone never decides the tag.** The calm Tahoe note (MSG-10309) is safety urgent with a tow. The "lose my mind" wiper message is soon, and the "honestly furious" touchscreen message is routine.
4. **The real limit is bays, not sorting.** 24 Monday bays for 105 safety cars means 47 wait more than a day. That's the ask for the service team.
