# The story

## The idea

Every message the person sent is one dot. The dots never leave: they become a year, a clock, a question mark, a thread. On one slide the agents arrive as dots too, in rings around the messages. Anything new should use that idea or have a good reason not to.

It looks like a printed poster that moves: one flat colour for each slide, one sentence, one picture, and the picture is the chart. No gradients, glow, shadow or decoration.

## Rules

- **One fact on a slide.** The headline says it in one sentence, the number is in the key colour, the picture proves it.
- **The headline must be true for anyone who sees it.** Try one tool, a year that began in November, one day, two agents, half the history gone.
- **A slide shows itself only when the data supports it** (`show`). A missing slide is better than a weak one.
- **Hebrew:** short, natural, no gendered address (`שלחת`, `היה לך`, never `אתה` or `את`), no jokes that explain themselves. One and two have their own words: use `some()`, `within()` and `tally()` with a list such as `DAYS`, never a bare number. English names go through `en()` and dates in a headline through `keep()`, so they stay in one piece. A number right after an English word jumps to its other side, so do not write `AI, 2026` on a canvas. No invisible direction marks anywhere.
- **Time runs from right to left.** A clock face runs clockwise.
- **"לפחות"** whenever part of the history is gone.
- **The card** never has money, project names or message text.
- Text in a picture is at least 13 px, and nothing overlaps at 1440x900, 390x844 and 1024x600.

## A slide

An entry in `SLIDES` in `assets/story.js`:

| Field | Meaning |
|---|---|
| `id`, `bg`, `ink`, `key`, `dur`, `mood` | name, three colours, milliseconds, the music's mood |
| `side: true` | text on the right half and picture on the left, for round pictures |
| `show()` | whether this person's year has it |
| `title()`, `line()`, `note()`, `extra()` | the headline (`key()`, `tally()`, `en()`, `keep()`), a line, small print, a list. Any but the headline may return null |
| `dots(b, look, slide)` | returns `(i, set)`, which places message `i` with `set(x, y, radius, colour, alpha)`. `b` is the free box under or beside the text. Send dots the slide does not use to `away()` |
| `crowd(b, look)` | the same for agents |
| `scene(c, b, r, k)` | draws on a canvas over the dots. A pure function of `k.t`, the milliseconds since the slide opened; `Infinity` is the finished picture |

`R.dots[i]` is `[day of the year, minute of the day, tool, in the longest chat, project, is the favourite message]`.

## Trying it

`page.html#slide=clock` opens one slide, `#slide=clock&still` shows it finished, `#flat` draws the dots without a graphics card. `scripts/look.mjs` takes pictures, also in the middle of a move with `--at 700,1500`.
