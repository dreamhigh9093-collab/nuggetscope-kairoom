# Kai's Room job format (NuggetScope v5, "kairoom-v1")

The cloud morning task writes ONE job file a day to the Drive folder **nuggetscope_jobs**
named `nuggetscope_job_<YYYY-MM-DD>.json` (IST date).
GitHub Actions (or the owner's laptop, as backup) renders it in Blender (3D Kai in his room) and puts back:

- `nuggetscope_v5_<date>.mp4`: the finished Short, under 4.9 MB (Make Free accepts up to 5 MB)
- `nuggetscope_v5_<date>_sheet.jpg`: 6 frames, for checking
- `nuggetscope_job_<date>.status.json`: `state` is `rendering`, `rendered` or `failed` (with `step` and `error`)

You only write data. The laptop does the voice (am_michael, speed 1.2), lip sync, 3D render, captions, music and sound.

## Top level
```json
{
 "job_id": "2026-12-08",
 "format": "kairoom-v1",
 "title": "You Can't Hum With Your Nose Shut",
 "description": "Did it work? Tell me in the comments 👇\nOne fun line.\n\n#Shorts #science #funfacts",
 "tags": "comma,separated,tags",
 "ig_caption": "Did it work? 👇 ... 3-5 hashtags",
 "comment_question": "Did it work?",
 "hook_tag": "HUM WITH YOUR|NOSE SHUT?",
 "family": "Try It Now",
 "sources": ["source 1 with what it confirms", "source 2"],
 "lines": [ ...5-7 lines, normally 6... ]
}
```
- **title:** at most 60 characters, no `$` or `#`.
- **description:** line 1 is the comment question.
- **comment_question:** at most 6 words, ends with `?`.
- **hook_tag:** at most 5 words, shown big on frame 0. `|` forces a line break.
- **sources:** at least 2 real sources.
- **Optional:** `"music"` (`auto`, `groove`, `quirky`, `lofi` or `bed`), `"speed"` (default 1.2).

## A line
```json
{"text": "Your throat fills up, and the sound just stops.",
 "caps": "YOUR THROAT | *FILLS UP | AND THE SOUND | JUST *STOPS",
 "beat": false,
 "shot": { ... },
 "tags": [ ... ],
 "sfx":  [ ... ]}
```
- **text:** what Kai says. Write numbers as words ("one centimeter"), use no hard names, and add no stage directions.
- **caps:** the same words in capitals, split into groups of 2-4 words with `|`. `*` marks the yellow key word. The words must equal **text** exactly.
- **beat:** `true` adds a short pause before the line. Use it on the punchline, together with `"speed": 1.1` for that line.
- **Story (6 lines):**
  1. Hook: at most 9-10 words, a "you" claim.
  2. Why.
  3. Proof: a number or a visible change.
  4. Turn.
  5. Punchline (beat).
  6. Loop bridge: 1-3 words that run back into line 1, like "Which means".
- **Length:** 40-45 words in total (30-55 allowed), which is 13-18 s spoken.

## Anchors: when things happen
Times are tied to the words of the **same line**:

| Anchor | Meaning |
|---|---|
| `"w:gravity"` | start of that word (lowercase, letters and digits only, so "you're" is `w:youre`) |
| `"w:the#2"` | the 2nd "the" in the line |
| `"w:gravity+0.2"` | 0.2 s after that word starts (`-` works too) |
| `"L"` | the line's voice starts |
| `"e"` | the line's voice ends |
| `"cut"` | the shot starts |
| `1.5` | a number: seconds after the voice starts |

## shot: camera, Kai, props, fx
```json
"shot": {"tod": "night", "cam": "wide", "spot": "right", "turn": 10, "punch": "w:stops",
         "acts":  [{"pose": "idle", "emo": "worried"}, {"at": "w:stops", "pose": "facepalm", "emo": "deadpan", "look": "cam"}],
         "props": [{"type": "card", "emoji": "🔇", "text": "STOP", "color": "red", "at": "w:stops"}],
         "fx":    [{"type": "question", "at": "w:nowhere"}]}
```
- **tod** (lighting tells the time of day): `morning` (warm), `day` (white), `night` (blue, with the lamp and the Moon). Change it or the camera on every cut.
- **cam:**
  - `wide`: full body and the room. Use it whenever there are props.
  - `medium`: from the knees up.
  - `close`: head and shoulders, good for reactions.
  - `low`: hero angle from below.
  - Props force `wide`.
- **spot:** where Kai stands.
  - `left`, `center` or `right`.
  - `bed`: Kai lies asleep in bed, always with pose `sleep`. Good for sleep or night facts.
- **turn:** optional, degrees.
- **punch:** optional quick zoom on a word. Use it on the punchline.
- **acts:** Kai's acting.
  - The first act holds from the cut; each later act needs an `at`.
  - Change pose on the key words: 2-3 acts per line.
  - **pose:**
    - `idle`
    - `stretch` (both arms up)
    - `cheer`
    - `hips` (hands on hips)
    - `present` (opens a hand toward the props, screen right)
    - `presentB` (same, screen left)
    - `shrug`
    - `cringe` (hands at chest, scrunched)
    - `pointup`
    - `think` (hand to chin)
    - `wave`
    - `facepalm`
    - `sleep`
  - **emo:** `happy`, `excited`, `smug`, `deadpan`, `worried`, `curious`, `shocked`, `sleep`.
  - **look:** `cam` (default), `prop` (looks at the props) or `up`.
- **props:** at most 2 per line. They stand to Kai's right, inside the safe area.
  - Fields every prop takes:
    - `at`: pops in, default at the cut.
    - `until`: optional.
    - `slot`: `low`, `mid` or `high`.
    - `size`: about 0.8-1.3.
    - `dx`: about -0.5 to 0.5.
  - **`card`:** a printed paper sign on a wooden easel standing beside Kai, with `emoji`, big `text` (max 10 chars, like "1 CM", "STOP", "8 HRS") and an optional `sub` line, plus `color`.
  - **`icon`:** a big emoji printed on a round sign on a pole, like 🍿 or 👃. `color` sets the printed rim (default teal).
  - **`orb`:** a coloured ball (planet, drop, cell), with an optional short `label`.
  - **`arrow`:** `dir` is `down`, `up`, `left` or `right`, plus `color`. Put it in slot `high` above a card or stack.
  - **`stack`:** squishy column of blocks on a small side table.
    - `n` blocks (3-6), `color`.
    - `squish`: anchor where it squashes.
    - `grow`: anchor where it springs back.
    - `start`: 1 normal, 0.5 squashed.
  - **`bars`:** 2-3 growing bars on a small side table: `values` [numbers], `labels` [short words], `colors`.
  - **colors:** `gold`, `red`, `blue`, `teal`, `green`, `white`, `pink`, `orange`, `purple`.
  - **Emoji:** use common, clearly drawn ones that match the fact. Never use money signs, flags or hand gestures that can offend.
- **fx** (near Kai's head): `zzz`, `question` (?), `exclaim` (!), `sparkle`, each with `at` and an optional `until`.

## tags (2D text boxes) and sfx
- **tags:** `[{"text": "GRAVITY", "at": "w:gravity", "until": "e", "color": "red", "y": 230, "x": 540, "box": true}]`
  - At most 4 words.
  - `y` 150-1180 (captions sit at 1330).
  - `x` 200-760 (YouTube's buttons cover the right edge).
  - Use them rarely. The hook text (line 1) and the gold comment question (last line) are added automatically at the top.
- **sfx:** `[{"type": "bonk", "at": "w:stops", "gain": 0.5}]`. Types:
  `swish ding rimshot scratch bonk inhale heartbeat whoosh slide pop plop gulp boing bubbles sizzle sparkle thud slam tock zip alarm`.
  - Cuts get a swish, props a pop, and a `beat` line a rimshot after it, all automatically.

## Rules the checker enforces (`validate.py`)
- 5-7 lines.
- The caps words equal the spoken words.
- Every `w:` anchor is a word of its own line.
- Only the names listed above.
- At most 2 props per line.
- Spoken length 12-19 s.
- **The last line is framed exactly like line 1:** same set, camera, spot and opening pose, no props. The checker copies these over itself, so the replay looks seamless.

## Good habits
- **Line 1:** Kai is already moving at frame 0, with a pose change on the key word. Show the hook's object as a prop or icon.
  The engine opens every video on a close-up of Kai already reacting (the strongest `emo` in line 1's acts: shocked, curious,
  worried, excited, smug or deadpan, in that order) and cuts to line 1's own shot on its second act. So give line 1 a strong
  emotion and put the second act on the hook's key word. The last line is framed like that opening, so the loop stays seamless.
- **Proof line:** a `card` with the number, or `bars`.
- **Punchline:** `beat: true`, emo `smug`, a `punch` on the key word, and `sparkle` if it's fun.
- **Variety:** change tod, cam or spot on every cut, and use a different pose on every line.
- **See the example:** `sample_job_hum.json` in the same Drive folder.
