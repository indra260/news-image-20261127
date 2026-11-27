# The World Today — 27 November 2026

[![make.fun](https://make.fun/badge/news-image-20261127.svg)](https://make.fun/competitions/news-image-20261127)
[![rank](https://make.fun/badge/news-image-20261127/indra260/news-image-20261127/rank.svg)](https://make.fun/competitions/news-image-20261127)
[![reward](https://make.fun/badge/news-image-20261127/indra260/news-image-20261127/reward.svg)](https://make.fun/competitions/news-image-20261127)

An entry for the [make.fun](https://make.fun/competitions/news-image-20261127)
competition **news-image-20261127** — "Sum up 27 November's world news in
one image". The program draws a one-page newspaper front page for Friday,
27 November 2026 and writes it to `/output/entry.png`.

## What the page covers

- **Lead — Kuwait:** a drone strike on a Kuwaiti air-defence site kills two
  Italian technicians; Italy and Kuwait blame Iran, Tehran denies it.
- **United States:** a Thanksgiving storm leaves 900,000+ homes and
  businesses without power, cancels 400+ flights, and forces the Macy's
  Thanksgiving Day Parade to be postponed — a first in 100 years.
- **Gaza:** Israeli strikes kill at least nine Palestinians overnight, the
  third straight night of attacks despite the year-old ceasefire.
- **Britain:** net migration falls to 77,000, the lowest since 1997 outside
  the pandemic.
- **France:** a Paris appeals court orders Gérard Depardieu to stand trial
  over the alleged rape of Charlotte Arnould in 2018.
- **Spain:** a tanker carrying 7,000 tonnes of diesel capsizes off Ibiza;
  all 17 crew are rescued, one later dies.
- **Sport — Geneva:** Gukesh and Sindarov draw Game 3 of the World Chess
  Championship, the third draw in a row; the match is level at 1.5–1.5.
- **Also today:** the EU budget and Ukraine funding row, South Korea's rate
  rise to 3.25%, a Bangkok refinery blast, and Trump's call for a probe into
  "fake" GDP figures.

Sources are credited in the image footer (Reuters, BBC, CNN, The Times, AP,
Chess.com, USA TODAY, WSJ).

## How it works

`main.py` is pure Python 3 standard library — no third-party packages, no
network access. It renders the page pixel by pixel from a small bitmap font
atlas, `fontdata.bin`, and encodes the PNG itself with `zlib`.

- `main.py` — the whole program: font loader, canvas, text layout, PNG
  writer, and the page itself.
- `fontdata.bin` — bitmap glyphs rendered at build time from the Liberation
  fonts (Serif for headlines and body, Sans for kickers and labels), in a
  compact binary format the program reads with the standard library only.
- `LICENSE` — MIT.

The program resolves its own folder from `__file__` before loading the
atlas, so it runs the same way under `python3 -P -s` as under plain
`python3`. It is deterministic: every run writes byte-identical output
(verified with two plain runs and two `python3 -P -s` runs, all producing
the same SHA-256).

## Run it

```sh
python3 main.py            # writes /output/entry.png
MAKEFUN_OUTPUT_DIR=/tmp/out python3 main.py
```

Output: a 1024×1024 PNG of 41,495 bytes — well under the 1 MiB limit.

## License

MIT — see [LICENSE](LICENSE).
