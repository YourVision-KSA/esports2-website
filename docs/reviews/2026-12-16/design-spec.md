# E-SPORTS 2: design spec to reach the Prime eLeague level of finish

Author: ui-ux-designer · 2026-12-16 · Code audited: branch review/vote-overhaul (HEAD a3e55f0)
Status: proposal for the design lead. Nothing in the repo was edited.

Personas used for the walk-through:
- **Faisal**, 19, student, on an iPhone (390 px), arrives from an Instagram link to vote, comes back later to register for FIFA.
- **Noura**, visitor, on a phone, wants an entry badge for the finals day.
- **Abu Khalid**, the owner, on a 1440 px laptop: opens the site and the staff area and judges both by looking.
- **Sara**, supervisor (read-only staff), on a laptop: checks how the vote and registration are going.
- **Majed**, referee, on a phone at the venue: enters results.

The screenshots (`shots/…` below) stayed on the reviewer's machine; re-create them with scripts/review_demo/start.sh and a headless browser at 1440 and 390 px.
They were captured in headless Brave with reduced motion on, at 1440×900 and 390×844, from the three demo servers.
Staff pages used a session created for the demo superuser through Django's test client; no password was typed.

---

## 1. Top problems, ranked by effect on users

| # | Problem | Who it hurts | Evidence |
|---|---|---|---|
| 1 | **Inner pages have no navigation.** `/vote/`, `/register/`, `/bracket/`, `/attend/` and `/r/…` show only the logo and an English tag (VOTE, REGISTER, LIVE BRACKET, MY SEAT, ATTEND). There is no way to move from the bracket to registration, or back to a section, except the logo. On phones the tag collides with the gold «2» badge. Prime shows the same navigation on every page, with the current page marked. | Faisal, Noura, the owner | `shots/bracket-1440.png`, `shots/register-390.png` (tag under the «2»), `shots/manage-390.png` |
| 2 | **The staff area is stock English Django**: "Django administration" on a light-blue bar, English login, app captions "CORE", "OTP_TOTP", "Tier stats", English column headers and status values ("Confirmed"), a truncated date column ("26, 4:52 p.m"). The owner sees this first when he opens the admin. The cause is `USE_I18N = False` in `esports/settings/base.py:101` plus no template overrides. | Owner, Sara | `shots/stafflogin-1440.png`, `shots/staffidx-vote-1440.png`, `shots/staffidx-vote-390.png`, `shots/playerlist-1440.png` |
| 3 | **The vote page reads as a raw form.** You get 14 photo tiles with white native radio circles on top of the art, then a separate team box, then a long form. Nothing tells Faisal which game he picked once he scrolls to the fields. On phone, Arabic titles overlap the logo text baked into the art («كول أوف ديوتي» over "CALL OF DUTY", the platform chip over "OVERWATCH"). | Faisal | `shots/vote-390.png`, `shots/vote-1440.png` |
| 4 | **Cards carry no state.** The registration chooser shows «المقاعد: 0» for Rocket League and FIFA with the same «سجّل الآن ←» link as a game with free seats. The existing string SEATS-FULL is unused, and nothing tells the player he will join a waitlist. The bracket overview cards show no progress, current round or champion. | Faisal | `shots/register-1440.png`, `shots/bracket-1440.png` |
| 5 | **Thin pages on a wide screen.** `/bracket/` is three cards on an empty page, and `/vote/results/` is a bare table. Neither page has a heading area, a fact strip or anything that says where you are. Prime's tournament page has a hero, a fact strip (game, platform, team size, participants n/max), tabs and a timeline. | Owner | `shots/bracket-1440.png`, `shots/voteres-1440.png` |
| 6 | **Machine-made decoration and empty states that look broken.** The home page has the section tags «01 · TOURNAMENTS», «02 · ZONES», «03 · SCHEDULE» and «04 · PRIZES» (the owner dislikes this) and large rank numerals 1/2/3 in prizes. The countdown shows four «--» cells. The schedule shows two «--:--» rows, both saying the schedule comes later, under three day tabs that change nothing. The footer social icons all link to `#`. | Owner | `shots/home-event-top.png`, `shots/home-event-mid.png`, `shots/home-vote-1440.png` |
| 7 | **The player status page hides its main action.** On `/r/<token>/` the badge link («بطاقة الدخول») renders as plain accent text that looks like a heading. The table label for the single tournament reads «البطولات» (plural, from NAV-GAMES). | Faisal after registering | `shots/manage-390.png` |
| 8 | **Form controls fall below the WCAG 1.4.11 contrast minimum.** Input border `--line-strong` #2C3D5C on `--surface` is **1.66:1** (3:1 required). Radios and checkboxes use the browser default. | Everyone using a form | computed; `static/css/base.css:476` |

Already good, so keep them: the bracket tree at 1440 (`shots/bdetail-1440.png`) and its phone restack (`shots/bdetail-390.png`); the referee results page and the door check-in page, which are already Arabic and on-brand (`shots/results-390.png`, `shots/checkin-390.png`); the home hero with its bold headline and 3D controller (`shots/home-vote-1440.png`).

Found outside this task's scope, and passed on for an owner decision (see §8): the 14 vote images added today (`ccbe276`, 2026-12-16) are official key art with game logos baked in (LEAGUE OF LEGENDS, VALORANT, FORTNITE, OVERWATCH). This conflicts with the imagery rule in `docs/frontend.md` («EVOKES its game without using game IP (no official art, logos or characters)»). It also causes the title collisions in problem 3.

---

## 2. Shared pieces

All of these pieces go in `static/css/base.css` and in small partials under `templates/partials/`. No new dependencies. Hex values appear only in `:root`.

### 2.0 New tokens (`:root`)

```css
--cut: 12px;            /* corner cut for cards, panels, CTAs */
--cut-sm: 7px;          /* chips, small buttons, selection mark */
--field-line: #5B6E92;  /* input/control borders: 3.53:1 on --surface, 3.71:1 on --bg-2 (WCAG 1.4.11) */
--field-line-rgb: 91 110 146;
--head-h: 68px;         /* sticky site header height, desktop */
```

**Cut-corner shape (one recipe, used everywhere).** Prime is consistent about its cut corners, and we will be too. The cut goes on the top-left and bottom-right corners only:

```css
.cut { position: relative; clip-path: polygon(var(--cut) 0, 100% 0, 100% calc(100% - var(--cut)), calc(100% - var(--cut)) 100%, 0 100%, 0 var(--cut)); }
/* redraw the border across the two cut corners (clip-path removes it there) */
.cut::before, .cut::after { content: ""; position: absolute; width: var(--cut); height: var(--cut); pointer-events: none;
  background: linear-gradient(to bottom right, transparent calc(50% - 0.75px), var(--cut-line, var(--line)) calc(50% - 0.75px) calc(50% + 0.75px), transparent calc(50% + 0.75px)); }
.cut::before { top: 0; left: 0; }      /* physical on purpose: clip-path polygons are physical. */
.cut::after  { bottom: 0; right: 0; }  /* Comment this as the one allowed left/right exception. */
.cut-sm { --cut: var(--cut-sm); }
```

Focus on any clipped interactive element must be an **inset** ring, because clip-path also clips outlines and box-shadows:
`.cut:focus-visible, .cut:has(:focus-visible) { outline: 2px solid var(--text); outline-offset: -5px; }`.

Use `.cut` on: cards, panels (`.panel`), fact cells, page-head image frames, primary and secondary buttons, chips (`.cut-sm`). Do not use it on text inputs, which keep square corners for a clean typing area.

### 2.1 Site header and navigation (`templates/partials/site_head.html`), on every public page

Replace both the home `<nav class="nav">` (home.html:18-34) and the `funnel-head` block in `base.html`. The home page then uses the same partial (`{% block header %}` is no longer emptied).

Markup:
```html
<header class="site-head">
  <div class="wrap site-head-row">
    {% include "partials/brand.html" %}
    <nav class="site-nav" aria-label="{{ content.NAV_LABEL }}">
      <ul>
        <li><a href="/" {% if request.path == "/" %}aria-current="page"{% endif %}>{{ content.NAV_HOME }}</a></li>
        <li><a href="/#games">{{ content.NAV_GAMES }}</a></li>
        {% if vote_open %}<li><a href="/vote/" {% if request.path|slice:":6" == "/vote/" %}aria-current="page"{% endif %}>{{ content.NAV_VOTE }}</a></li>{% endif %}
        {% if phase == "permits" %}<li><a href="/vote/results/" …>{{ content.VOTE_RESULTS_TITLE }}</a></li>{% endif %}
        {% if registration_open %}<li><a href="/register/" …>{{ content.NAV_REGISTER }}</a></li>{% endif %}
        {% if phase == "event" or phase == "archive" %}<li><a href="/bracket/" …>{{ content.NAV_BRACKET }}</a></li>{% endif %}
        {% if attend_open %}<li><a href="/attend/" …>{{ content.NAV_ATTEND }}</a></li>{% endif %}
        <li><a href="/#schedule">{{ content.NAV_SCHEDULE }}</a></li>
        <li><a href="/#faq">{{ content.NAV_FAQ }}</a></li>
      </ul>
    </nav>
    {# Phase CTA: one, the same logic as today's home .cta (home.html:27-31). Hidden when it points to the current page. #}
    <a class="btn-primary cut site-cta" href="…">…</a>
  </div>
</header>
```

Rules:
- **No per-visitor state.** Use only `request.path` (the cache key is the URL, so this is safe), `phase`, `vote_open`, `registration_open` and `attend_open`. **Never** use `user`, `messages` or `csrf_token` in this partial.
- `aria-current="page"` styling: text `--text`, plus a 3px accent bar under the item (`box-shadow: inset 0 -3px 0 var(--accent)`). Other items are `--muted` and turn `--text` on hover. Anchor items (`/#games`, `/#schedule`, `/#faq`) are never marked current.
- Desktop (≥ 960 px): one row 68 px high, `position: sticky; top: 0; z-index: 20; background: rgb(var(--bg-rgb) / 0.92); backdrop-filter: blur(8px); border-block-end: 1px solid var(--line)`. Brand at the inline start, nav in the middle (gap 26 px, 15 px Rubik 500), CTA at the inline end.
- Phone (< 960 px): row 1 holds the brand (emblem 44 px, title 17 px) and the CTA (compact, 14 px, padding 8×14). Row 2 is the nav as **one horizontal scroll strip**: `overflow-x: auto; scroll-snap-type: x proximity; scrollbar-width: none`, items 44 px tall (touch target), 14 px, gap 20 px, with a 24 px fade mask at the inline end so the user can tell it scrolls. No hamburger and no JS. The current item is scrolled into view by a 3-line addition to `static/js/main.js` (`scrollIntoView({inline:"center", block:"nearest"})` on `[aria-current]`). Without JS the strip still works.
- Delete the English `funnel_tag` blocks in every template, along with `.funnel-tag`. The breadcrumb (2.2) replaces them.
- Footer: hide each social icon whose URL is not configured. Today all four are `href="#"` (base.html:34-37). With no URLs, render no `.socials` block at all; an empty footer row looks intentional, a dead link does not.

### 2.2 Page heading (`templates/partials/page_head.html`)

Used at the top of every inner page. Parameters: `crumbs` (list of (label, url)), `title`, optional `lead`, optional `en` (game English name), optional `image` (a static path), optional `chips` (block), optional `facts` (block).

- Breadcrumb: `<nav aria-label="{{ content.CRUMBS_LABEL }}"><ol class="crumbs">`. Items are 13 px `--muted` with a `‹` separator (aria-hidden, which points the right way in RTL) and the last item `--text` with `aria-current="page"`. Example: «الرئيسية ‹ المباريات ‹ روكيت ليج».
- H1: Alexandria 800, `clamp(30px, 5vw, 48px)`. The **bold** element the owner likes: a 4 px × 44 px accent slash (`skewX(-12deg)`) at the inline start of the H1 baseline. Use the existing `.tag .slash` look, larger.
- Lead: 16–17 px `--body`, max 60ch.
- With `image` (game pages): full-bleed band 260 px tall on desktop and 180 px on phone. The image is `object-fit: cover; opacity: 0.38` with `linear-gradient(to top, var(--bg) 8%, rgb(var(--bg-rgb)/0.55) 60%, rgb(var(--bg-rgb)/0.2))`. Heading content sits at the bottom of the band. **No text sits over the bright part of the art**; the gradient stops at 0.55 alpha behind the text (white on that blend measures 18.6:1).
- Without `image`: plain `--bg` with the existing faint magenta radial at the top inline end. Padding block 36 px / 28 px on phone.
- Container: `.wrap` (max 1200 px). **Delete `.funnel { max-width: 560px }` as the page width**, because it is what makes `/bracket/` and `/vote/results/` look empty at 1440. Forms keep a narrow column (see 2.6) inside a wide page.

### 2.3 Card (`.card`), one anatomy for vote, register, bracket overview and home tournaments

```
┌ cut ─────────────────────────────┐
│  image 16:9 (no text on it       │  ← only a platform chip at the top start
│  except the platform chip)       │    and, on vote cards, the selection mark at the top end
├──────────── 3px rule ────────────┤  ← game theme colour (existing |accent filter)
│ روكيت ليج            [chip state] │  ← name_ar 18px/700 · state chip at the inline end
│ ROCKET LEAGUE                    │  ← name_en 11px Space Grotesk, --muted, letter-spacing .12em
│ ▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔ meter    │  ← optional (seats or matches)
│ المقاعد المتاحة 5 من 16     سجّل ← │  ← foot: fact + action
└──────────────────────────────────┘
```

- `background: var(--surface)`, `--cut-line: var(--line-strong)` with a 1px border of the same colour. Hover (pointer devices only, `@media (hover:hover)`): border `--accent`, lift 3 px, image `scale(1.04)`. With `prefers-reduced-motion`: no lift and no scale, colour change only.
- **Titles move off the image and into the body.** This fixes the logo-text collisions in `shots/vote-390.png` whatever art is used. The image keeps only a bottom shade (`linear-gradient(to top, rgb(var(--bg-rgb)/0.6), transparent 45%)`).
- Whole-card links: the card is an `<article>` and the **name** is the link, with `::after { content:""; position:absolute; inset:0 }` stretching the hit area. Keep the separate action text in the foot `aria-hidden="true"` so screen readers do not hear two links.
- Meter: 6 px tall, track `--surface-2`, fill `--accent` (8.4:1), `--gold` when full or waitlisted. It carries `role="meter" aria-valuemin=0 aria-valuemax={seats} aria-valuenow={taken}` plus a visible text equivalent next to it.
- Grid: `repeat(auto-fill, minmax(260px, 1fr))`, gap 20 px. At 1440 that gives 4 columns for vote and 3 for three games (`.grid-games` uses `minmax(320px,1fr)` so 3 games fill the row). At 390: vote is 2 columns (compact card, image 4:3, name 15 px, en hidden below 420 px); other pages are 1 column.

### 2.4 Fact strip (`.facts`)

Prime's strip of game · platform · team size · participants n/max. Ours:

```html
<dl class="facts">
  <div class="fact cut"><dt>{{ content.FACT_GAME }}</dt><dd>روكيت ليج</dd></div>
  <div class="fact cut"><dt>{{ content.FACT_PLATFORM }}</dt><dd dir="ltr">PS5</dd></div>
  <div class="fact cut"><dt>{{ content.FACT_FORMAT }}</dt><dd>{{ content.FACT_FORMAT_1V1 }}</dd></div>
  <div class="fact cut"><dt>{{ content.FACT_SEATS }}</dt><dd><span class="num" dir="ltr">11 / 16</span></dd></div>
</dl>
```
- Each cell: `--surface`, padding 14×18, `dt` 12 px `--muted` (6.5:1), `dd` 17 px 600 `--text` with numbers in Space Grotesk. Desktop: one row (`display:flex; gap:12px; flex-wrap:wrap`, cells `flex: 1 1 160px`). Phone: 2-column grid.
- **Unknown values look intentional**: the `dd` shows the muted text «يُعلن قريبًا» (existing COUNTDOWN-TBA wording is date-specific, so use the new FACT-TBA) in `--muted` with a 1px dashed `--line-strong` underline. Never show «--», «0» or a blank cell. **Prize money, sponsors and dates are never shown unless set in data.**

### 2.5 Status chip (`.chip` + modifier, class `cut-sm`)

12–13 px, 600, padding 4×10, a dot or icon is optional. One meaning per colour:

| Modifier | Use | Colours (text on chip bg over `--surface`) |
|---|---|---|
| `.chip-open` | registration open, seats free | `--accent` on accent 16% → 6.8:1 |
| `.chip-wait` | seats full, waitlist open | `--gold` on gold 14% → 8.0:1 |
| `.chip-full` | seats and waitlist full / closed | `--muted` on `--surface-2` → 5.9:1 |
| `.chip-live` | event phase, matches pending | `--error` (#FFB4AE) on live 14% → 9.2:1, with the existing pulsing `.live-dot` (static under reduced motion) |
| `.chip-done` | bracket finished / vote closed | `--silver` on `--surface-2` → 8.8:1 |
| `.chip-soon` | not started | `--muted` text, 1px dashed `--line-strong`, transparent bg |
| `.chip-pick` | the user's chosen vote card | `--ink` on `--accent` → 9.9:1 |

Colour is never the only signal: every chip has a text label.

### 2.6 Form field (`.field`)

- Wrapper: `display:flex; flex-direction:column; gap:6px; margin-block-end:18px`.
- Label: 14 px 600 `--text`. Optional fields carry «(اختياري)» in the label (already the pattern in REG-FIELD-EMAIL). Do not mark required fields with an asterisk.
- Input: height 48 px, `background: var(--bg-2)`, `border: 1px solid var(--field-line)`, padding 0 14 px, 16 px text (16 px avoids iOS zoom; today it is 15 px, `base.css:477`). Phone and email stay `dir="ltr"`, but the **placeholder and value align to the inline start** (`text-align: start` with `dir=ltr` on the input puts the text on the left. Add `text-align: right` for `[type=tel],[type=email]` so the field reads as part of the RTL form. Exception noted.)
- Focus: `border-color: var(--accent); outline: 2px solid rgb(var(--accent-rgb)/0.45); outline-offset: 1px`.
- Help text: 13 px `--muted`, below the input, linked with `aria-describedby`.
- Error: border `--error`, message under the field in 13 px `--error` with a 14 px warning icon, and `aria-invalid="true"` on the input. Keep the existing one-error-under-its-field structure.
- **Choice controls** (vote team question, attend kind): a **segmented pair** of `label.seg.cut-sm`, each wrapping a visually hidden radio (`position:absolute; opacity:0; inset:0; margin:0`). 48 px tall, `--surface-2`, border `--field-line`. Checked: `--accent` 2px inset ring (`box-shadow: inset 0 0 0 2px var(--accent)`) and text `--text`. Focus: the inset ring from 2.0.
- Checkbox (consent): a custom 22 px box with `appearance:none`, border 1.5px `--field-line`, and a checked state of accent fill with an ink check drawn by a `background-image` SVG data URI (CSP allows `data:` images). 44 px row height so the label is easy to tap.
- Form column: `max-width: 560px` inside the wide page. On desktop next to a summary (vote, register) the form sits in the second grid column.

### 2.7 Empty state (`.empty`)

For "nothing yet" (bracket before the draw, schedule TBA, no confirmed games, no results).

- Panel `.cut`, `--surface`, padding 36 px, centred column, max-width 520 px.
- A 40 px line icon in `--accent` (reuse the existing zone-card SVG style: calendar, trophy or controller), a title 18 px 700, one line of 14 px `--muted`, and an optional secondary action.
- **Exactly one message.** Never stack two TBA lines (today's schedule repeats the TBA message twice).

---

## 3. Screen specs

### 3.1 Vote (`/vote/`, `voting/form.html`)

Goal for Faisal: pick one game, see what he picked, fill three fields, submit, all on one page.

**Layout**
- Page head: crumbs «الرئيسية ‹ التصويت», H1 VOTE-TITLE, lead VOTE-INSTR, chip `.chip-open` with the new VOTE-CLOSES text when `site_config.vote_closes_at` is set («يغلق التصويت {date}»; date formatted `j F` in Arabic via the existing date handling; when unset, no chip).
- Desktop ≥ 1100: a two-column grid `minmax(0,1fr) 380px`, gap 32 px.
  - Main column: a section heading «اختر اللعبة» (H2 22 px with a small slash, no number) and the vote grid of 14 cards in 3 columns.
  - Aside (inline end, `position: sticky; top: calc(var(--head-h) + 16px)`): panel «بياناتك». Top of the panel holds the **selection summary**, then the team segmented pair, then the name, phone and email fields, consent, Turnstile and submit. The aside stays in view while the user scrolls the cards, so the choice and the submit button are always visible together.
- Phone: the cards come first (2 columns), then the same panel inline under them with `id="details"`. A **sticky bottom bar** (JS only, `hidden` until a card is checked) shows «اخترت: {game}» and a button «متابعة» that scrolls to `#details`. It is 64 px tall, `--surface` with a top border, and the page adds bottom padding while it shows.

**Vote card** (2.3 anatomy, as a `<label class="card pick cut">`)
- The native radio is visually hidden over the whole card (see 2.6) and stays in the DOM for no-JS and screen readers. The accessible name is the label content: name_ar, then name_en.
- Selection mark: a 30 px `.cut-sm` square at the image's top inline end. Unchecked: `--surface-2` at 85% with a 1.5px `--field-line` border and nothing inside. Checked: `--accent` fill with an ink check SVG (inline in the template, `aria-hidden`).
- Checked card: `box-shadow: inset 0 0 0 2px var(--accent)`, rule at full opacity, `.chip-pick` «اختيارك» in the body, and other cards at 100% (do not dim them; dimming hurts contrast).
- Platform chip: top inline start, `.cut-sm`, `--bg` at 80%, 11 px Space Grotesk.

**Selection summary** (top of the aside)
- No JS, or nothing chosen: `.empty`-style mini row with the muted text «لم تختر لعبة بعد». It is server-rendered and the same for everyone, so caching is not affected; the route is BYPASS anyway.
- After a choice (JS, `change` on `input[name=choices]`): a 64 px thumbnail (the card's image), «اخترت» 12 px muted above the game name 18 px 700, and a «تغيير» link that scrolls to the grid. On a server re-render with a choice (an error case), the template renders the summary for `checked` directly, so it also works without JS.
- Add to `static/js/main.js`, under 25 lines, no inline script.

**Errors**: VOTE_COUNT shows an `.error` block at the top of the aside **and** scrolls to and focuses the grid's heading (JS). Without JS it renders above the grid.

**Help panel** (counting rules, privacy link): move it under the submit button inside the aside, as a `<details>` with the summary «قواعد الاحتساب» (new). It is a long paragraph that most voters skip, and it stays available.

### 3.2 Vote done (`voting/done.html`, answered on the POST to `/vote/`)

- Page head without crumbs: H1 VOTE-DONE (or VOTE-DUP).
- A confirmation panel `.cut` at max-width 640 px containing:
  - the status icon (existing) with VOTE-DONE;
  - **the chosen game as a mini card** (thumbnail plus name). The view has the POSTed choice, so pass `chosen_game` to the template. **For VOTE-DUP show no game**, so the page does not reveal what an earlier ballot chose;
  - the next step: VOTE-DONE-NEXT «تُعلن النتائج بعد إغلاق التصويت في {date}.» when `vote_closes_at` is set, otherwise VOTE-DONE-NEXT-TBA «تُعلن النتائج بعد إغلاق التصويت.»;
  - actions: the primary «العودة إلى الرئيسية» (new NAV-BACK-HOME) and a ghost button «تعرّف على المناطق» linking `/#zones` (reuse NAV-ZONES text «المناطق»).
- Held ballots get the same page (no change to anti-abuse behaviour).

### 3.3 Vote results (`/vote/results/`)

- Page head: crumbs, H1 VOTE-RESULTS-TITLE, and the chip `.chip-done` «انتهى التصويت» (new CHIP-VOTE-CLOSED).
- A fact strip with the existing numbers: «الأصوات المحتسبة» {counted} and «قيد المراجعة أو المستبعدة» {held}. The two labels are split out of VOTE-RESULTS-NOTE as new keys.
- **Ranked bars instead of a table**, max-width 880 px. Each row is 56 px tall:
  - rank text «الأول / الثاني / الثالث» is **not** used; order alone shows rank;
  - row layout: game name (16 px 600) at the inline start, count (Space Grotesk 18 px 700, `dir=ltr`) at the inline end, a bar below the name in `--accent`, width = votes / max votes, height 8 px, track `--surface-2`;
  - games whose `Game.status == confirmed` get `--gold` bars and the chip `.chip-wait`-coloured «اعتُمدت» (new CHIP-CONFIRMED). This is a fact from the database, not a claim;
  - the bar widths are set with `style="--w: 62%"` in the template (inline styles are allowed by the CSP `style-src 'unsafe-inline'`, `core/middleware.py:50`), and CSS `width: var(--w)`.
- Under the bars: VOTE-RULES in a `<details>` (same as 3.1).

### 3.4 Bracket overview (`/bracket/`)

- Page head: crumbs «الرئيسية ‹ المباريات», H1 BRACKET-TITLE, and the chip `.chip-live` LIVE-NOW «مباشر الآن» while the phase is `event` and any match is pending; `.chip-done` in `archive`.
- `.grid-games` with one card per confirmed game (2.3), image 16:9. The body holds:
  - a state chip: «لم تبدأ» `.chip-soon` (0 matches done) / «جارية» `.chip-live` without a dot (1–14 done) / «انتهت» `.chip-done` (final done);
  - a fact line «المباريات المنتهية» + `n / 15` plus the meter;
  - «الدور الحالي: {round title}», using the existing ROUND-1…4 strings, where the round is the lowest round with a pending match. It is hidden when finished;
  - when the final is done: a gold row with a trophy icon and «البطل» + gamer tag (`--gold`, 18 px 700);
  - foot action «عرض المباريات ←» (new BRACKET-OPEN).
- View change (`bracket/views.py` overview): per game, compute `done`, `total`, `current_round`, `champion` in one query (`Match.objects.filter(game__in=…).values("game","round","status")`). Public data only, and the 30 s cache is unchanged.
- Empty state (no confirmed games, or no matches drawn yet): `.empty` with a trophy icon, title BRACKET-EMPTY-TITLE «تُنشر شجرة المباريات بعد القرعة», and no action.
- Below the cards on desktop, nothing. Three full-width cards at 1440 (each ~380 px) fill the row, and the page ends at the footer. Do not pad it with invented content.

### 3.5 Bracket detail header (`/bracket/<slug>/`)

Keep the tree exactly as it is. Replace only `.bracket-head`:
- Page head **with the game image** (2.2): crumbs «الرئيسية ‹ المباريات ‹ {game}», H1 name_ar, `en` tag, chips (LIVE / done as in 3.4), plus the existing «يتحدّث الجدول تلقائيًا» indicator moved into the chip row (JS still un-hides it).
- Fact strip: «اللاعبون» 16 · «المباريات المنتهية» n / 15 · «الدور الحالي» {round} · «البطل» {tag} or FACT-CHAMPION-TBA «يُحسم في النهائي». This replaces BRACKET-META.
- **Game switcher tabs** (like Prime's tabs): directly under the fact strip, a row of links, one per confirmed game. Each tab is 44 px tall; the current game carries `aria-current="page"`, `--text`, and a 3 px accent bar in that game's theme colour (`--g`); others are `--muted`. They are real links (`/bracket/<slug>/`), not JS tabs, and on phone they use the same horizontal scroll strip as the nav. `<nav aria-label="{{ content.BRACKET_GAMES_LABEL }}">`.
- `bracket-live.js` must also update the "done" count and current round in the fact strip: add `data-fact="done"` and `data-fact="round"` hooks. If that is too much for P1, render them server-side only; the 30 s cache keeps them close enough.

### 3.6 Registration: choose (`/register/`)

- Page head: crumbs «الرئيسية ‹ التسجيل», H1 REG-TITLE, lead REG-CHOOSE.
- **Replace the «1/2» step badge with a two-part progress bar** (no numerals): two segments 4 px tall, the first `--accent`, the second `--line-strong`, labelled «اختر البطولة» and «بياناتك» (12 px). The current label is `--text` and has `aria-current="step"`. Use the same component on the form page with the second segment lit.
- Cards (2.3) with state from data (`left`, `game.waitlist_cap`, waitlist count):
  - seats free: chip «التسجيل مفتوح» `.chip-open`; meter `taken/seats`; foot «المقاعد المتاحة {left} من {seats}» + action «سجّل الآن ←» (HERO-BTN-1);
  - seats full, waitlist open: chip «قائمة انتظار» `.chip-wait`; gold meter at 100%; the foot shows the existing SEATS-FULL line and the action «انضم إلى قائمة الانتظار ←» (new REG-CTA-WAITLIST);
  - all full: chip «اكتمل العدد» `.chip-full`; the card has no link; the foot shows REG-FULL; image at `filter: grayscale(0.6)` (text keeps full contrast).
- Platform chip on the image; the fact row in the body: «فردي — لاعب ضد لاعب» (FACT-FORMAT-1V1).

### 3.7 Registration: form (`/register/<slug>/`)

- Page head: crumbs «… ‹ التسجيل ‹ {game}», H1 «التسجيل في {game}» (existing REG-TITLE + game, keep the current wording), the progress bar with step 2 lit.
- Desktop: a two-column grid like the vote page. The aside (sticky) holds a **game summary card**: image, name, platform chip, state chip, seats meter, and «تغيير البطولة» (new REG-CHANGE-GAME) linking `/register/`. When the game is full, the aside shows the waitlist notice (SEATS-FULL) **above** the form, so the player knows before typing.
- Phone: the game summary collapses into a 72 px row at the top (thumbnail, name, chip, «تغيير»).
- Fields: 2.6. The gamer-tag label keeps `player_id_label_ar`. Under the phone field add help text REG-PHONE-HINT «مثال: 05XXXXXXXX». Check that the validator in `registration/forms.py` accepts that shape before shipping the hint; if it also accepts +966, the hint stays as written.
- Submit: full-width primary `.cut` 52 px «تأكيد التسجيل».

### 3.8 Registration: success / status (`/r/<token>/`, `registration/manage.html`)

- Status panel at the top, `.cut`, 4 px border at the inline start:
  - CONFIRMED: accent border, the existing check icon, REG-OK-CONFIRMED as H1 (24 px);
  - WAITLISTED: gold border, REG-OK-WAITLIST with the position in a large gold Space Grotesk number (32 px) inside the sentence;
  - withdrawn: `--muted` border, REG-WITHDRAWN.
- **Manage link box** (shown on the first visit, as today): a `.panel` with REG-SAVE-LINK, the link in a read-only 48 px LTR field and the «نسخ الرابط» button **next to it** (JS shows it, as now), then REG-LINK-EMAILED.
- Facts (a `dl.facts`, not a table): «البطولة» (new FACT-TOURNAMENT; fixes the plural «البطولات»), gamer tag, full name.
- Actions:
  - CONFIRMED: **primary** `.btn-primary.cut` «اعرض بطاقة الدخول» (new BADGE-OPEN) → `/r/<token>/badge/`. Today it is an unstyled `.btn` (`manage.html:48`) and reads as a heading;
  - withdraw: move to the bottom, separated by a 1px line and 32 px of space, as a quiet text-style button «الانسحاب من البطولة» in `--muted` with underline. Keep the confirm step.

### 3.9 Attend (`/attend/` and `attend_success.html`)

- Page head: crumbs, H1 ATTEND-TITLE, lead ATTEND-INTRO.
- Kind: **two large choice cards** (segmented, 2.6, 72 px tall, each with a line icon): «زائر» / «عارض (بوث)». The org field appears only when «عارض» is checked: CSS `:has()` on the fieldset handles it, with no JS needed (`form:has(input[value=booth]:checked) .field-org { display:flex }`, otherwise `display:none`). Without `:has()` support the field shows, which is acceptable.
- Success: the status panel (accent), ATTEND-SAVE-LINK, the link box with copy (as 3.8), the primary «اعرض بطاقة الدخول» (BADGE-OPEN) and a secondary «أرسل الرابط عبر واتساب» (existing ATTEND-WHATSAPP).

### 3.10 Home changes (`core/home.html`)

P1 only; the hero stays as it is (the owner likes it).
1. Header: use `partials/site_head.html` (2.1), and remove the hero's own `<nav>`. The hero keeps its full-bleed background, starting under the sticky header.
2. **Section tags: drop the numbers.** «01 · TOURNAMENTS» becomes «TOURNAMENTS», and the same for ZONES, SCHEDULE, PRIZES and the rest. Keep the slash and the letter-spaced English word, which belong to the approved identity. Also update the motif line in `docs/frontend.md` that cites «`01 · TOURNAMENTS`».
3. **Countdown when no date is set:** do not render the four «--» cells. Render one line: the COUNTDOWN-LABEL text replaced by a `.chip-soon` chip «يُعلن التاريخ قريبًا» (COUNTDOWN-TBA). Cells render only when `site_config.event_start_date` exists.
4. **Schedule when TBA:** remove the day tabs and the two «--:--» rows. Show one `.empty` panel: calendar icon, SCHEDULE-TBA, no action. When real rows exist later, the tabs must be real (`<a href="#day-1">` jumps or `<details>`), not styled spans.
5. **Prizes:** remove the large 1/2/3 numerals (`.podium b`). Replace each with a 6 px × 40 px vertical bar in gold / silver / bronze at the inline start of the row. The headings «المركز الأول/الثاني/الثالث» already say the rank. No prize amounts unless decided.
6. Tournament cards (`#games`): use the 2.3 card with the state chip and seat meter (same data as 3.6), so the home page and `/register/` show the same truth.
7. Footer socials: hide until URLs exist (2.1).

---

## 4. Staff area

Today: English stock Django for login, index, lists and forms. The referee and door pages are already Arabic and on-brand, and stay as they are, apart from the shared header in 4.6.

### 4.1 Turn Django's Arabic on

- `esports/settings/base.py:101`: set `USE_I18N = True`. `LANGUAGE_CODE` is already `"ar"`. Django ships Arabic admin translations, verified in the installed package (`Site administration` → «إدارة الموقع», `Filter` → «مرشّح», `Recent actions` → «آخر الإجراءات»). Do not add `LocaleMiddleware`; there is one language.
- Risk check: public templates use only `|date:'c'` and `|date:"H:i"` (`home.html:60`, `checkin.html:16,35`), and neither is language-dependent. Run the full `pytest`. Tests that assert English admin or validation text will need their expected strings updated, and Django's own form errors (e.g. «هذا الحقل مطلوب.») will now be Arabic on public forms. That is intended, but list each new message the user can see so the arabic-editor can check it.
- Three Django strings read badly, so override them: «ادخل» (Log in), «اختر %s لتغييره» (change-list title) and «إدارة جانغو». The login gets its own template (4.2). Change-list titles: a mixin `ArabicTitleMixin.changelist_view` sets `extra_context["title"] = self.model._meta.verbose_name_plural`. Header: `admin.site.site_header`, `site_title` and `index_title` from content (STAFF-SITE-HEADER, STAFF-HOME-TITLE).
- Model and choice labels shown to staff: set Arabic `verbose_name` / `verbose_name_plural` on Game, SiteConfig, Ballot, Player, Registration, Invitation, Match, AuditLog and OutboxEmail, and Arabic labels on the five `Status` TextChoices (reuse EMAIL-STATUS-* for registration, INVITE-STATUS for invitations). This produces `AlterModelOptions` / `AlterField` migrations with **no SQL**, which is safe. Take the text from `core/content.py` (rule 1).

### 4.2 Branded Arabic login (`templates/core/staff_login.html`)

Keep `admin.site.login_template = "core/staff_login.html"` and `StaffLoginForm`. Rewrite the template to **extend `base.html`**, not `admin/base_site.html`, so it uses our fonts, tokens and RTL:
- `{% block header %}`: brand only (no public nav, no CTA). `{% block footer %}`: empty.
- Centred `.panel.cut`, max-width 420 px, 64 px from the top (24 px on phone). Inside:
  - the 56 px emblem, H1 «دخول فريق التنظيم» (new STAFF-LOGIN-TITLE), one muted line «هذه الصفحة لفريق التنظيم فقط.» (STAFF-LOGIN-NOTE);
  - fields (2.6): «اسم المستخدم», «كلمة المرور», and, when `form.requires_code`, «رمز التحقق» with `inputmode="numeric" autocomplete="one-time-code" dir="ltr"` and the help text «ستة أرقام من تطبيق المصادقة»;
  - the error note at the top in `.error` with the Arabic STAFF-LOGIN-INVALID / STAFF-LOGIN-THROTTLED (replace the two English rows);
  - a primary `.cut` 52 px button «تسجيل الدخول» (new STAFF-LOGIN-SUBMIT);
  - keep `{% csrf_token %}`, `next` and the password-reset link block (empty today).
- Set the labels in `StaffLoginForm.__init__` from content (`self.fields["username"].label = CONTENT["STAFF_LOGIN_USER"]`, and so on).
- `autocomplete="username"` / `"current-password"` on the fields.

### 4.3 Admin chrome (theme for every `/staff/` admin page)

Override these templates, all under `templates/admin/`:

| Template | What changes |
|---|---|
| `admin/base_site.html` | `{% block title %}` = `{{ title }} · {{ content.STAFF_SITE_HEADER }}`; `{% block branding %}`: emblem 40 px plus «لوحة الفعالية» linking to `{% url 'admin:index' %}`; `{% block extrastyle %}`: the font preloads plus `{% static 'css/staff-admin.css' %}`; `{% block nav-global %}`: links to «إدخال النتائج» `/staff/results/`, «تسجيل الحضور» `/staff/checkin/` and «عرض الموقع» `/`, each shown only if the user has the permission (reuse the checks in `core/staff.py`) |
| `admin/color_theme_toggle.html` | empty file: one dark theme, no toggle |
| `admin/index.html` | the staff home (4.4) |
| `admin/change_list.html` | **no override**; titles come from the mixin (4.1) |

`static/css/staff-admin.css` (new, about 120 lines) maps Django's CSS variables to our tokens on `:root, html[data-theme="dark"], html[data-theme="light"]`:
`--primary: var(--surface-2)`, `--secondary: var(--surface)`, `--header-bg: var(--bg-2)`, `--header-color: var(--text)`, `--header-link-color: var(--accent)`, `--breadcrumbs-bg: var(--bg)`, `--body-bg: var(--bg)`, `--body-fg: var(--body)`, `--body-quiet-color: var(--muted)`, `--link-fg: var(--link)`, `--link-hover-color: var(--accent)`, `--darkened-bg: var(--surface)`, `--selected-bg: var(--surface-2)`, `--selected-row: rgb(var(--accent-rgb)/0.10)`, `--button-bg: var(--accent)`, `--button-fg: var(--ink)`, `--button-hover-bg: #FFFFFF`, `--default-button-bg: var(--accent)`, `--border-color: var(--line)`, `--hairline-color: var(--line)`, `--object-tools-bg: var(--surface-2)`, `--message-success-bg: rgb(var(--accent-rgb)/0.14)`, `--message-error-bg: rgb(255 77 94 /0.14)`; set `font-family: var(--sans)` on `body` and `var(--display)` on `h1, #site-name`. To define the tokens, `@import` nothing; link `base.css` first (it only sets `:root` and element rules, so check it does not restyle admin `table`/`form p`. **If it does, extract the `:root` block into `static/css/tokens.css`** and link that from both).

Known Django admin RTL pitfalls to check while building (from past projects):
- `.module h2, .module caption` must keep readable text; if captions go light, re-check `--header-color` wherever it is used;
- breadcrumbs: Django 5 styles `nav > ol.breadcrumbs`, so keep that structure in any override;
- `forms.css` loads after `extrastyle` on change forms, so put change-form fixes under a more specific selector (`body.change-form …`);
- `.dashboard #content { width: 600px }` must be overridden for the new index (`width:auto`);
- wrap dates and references in `<bdi>` where Arabic text surrounds them; the "Created at" column truncating to «26, 4:52 p.m» (`shots/playerlist-1440.png`) needs `white-space: nowrap` on `td.field-created_at` and the Arabic date format that comes with i18n;
- `#nav-sidebar` is hidden below 768 px: set `admin.site.enable_nav_sidebar = False` and rely on the grouped index plus breadcrumbs.

### 4.4 Staff home (`admin/index.html` + `index()` context)

Make a subclass `core/admin_site.py: EventAdminSite(OTPAdminSite)` and use it where `urls.py:17` sets `admin.site.__class__`. Override `index(request, extra_context)` to add `dashboard = core.dashboard.build(request.user, now)`, a plain function with one query per model and no PII. Counts are shown only for models the user may view (`user.has_perm("app.view_model")`).

Layout (desktop: 12-column grid, `.wrap` 1200 px; phone: a single column):

1. **Phase band** (full width, `.panel.cut`, accent bar at the inline start). Label «المرحلة الحالية» (12 px muted) over the phase name, 28 px Alexandria (PHASE-NAME-* below). The inline end shows «المرحلة التالية: {name} — {date time}» from SiteConfig, or «لم يُحدَّد موعدها» if unset. Superusers get a ghost button «تعديل المواعيد» → SiteConfig change form.
2. **Counts row** (fact cells, 2.4 style, 4 across, 2×2 on phone). Each cell is a link to the filtered list. Show only cells for the current phase and later:
   - vote: «الأصوات المحتسبة» (`Ballot status=counted`) → `…/voting/ballot/?status__exact=counted`; «قيد المراجعة» (`held`) → `?status__exact=held`, number in `--gold` if > 0;
   - registration: «المؤكَّدون» (CONFIRMED, total and per game as small text «روكيت ليج 16 · فيفا 16 · كول أوف ديوتي 11»); «قائمة الانتظار» (WAITLISTED);
   - attendance: «بطاقات الحضور» (Invitation kinds visitor+booth, status sent) and «دخلوا فعلًا» (CHECKED_IN);
   - event: «المباريات المنتهية» `n / 45` with a per-game breakdown;
   - always, superuser only: «رسائل لم تُرسل» (OutboxEmail queued + failed) → `…/core/outboxemail/?status__exact=failed`, red chip if failed > 0.
3. **Next actions** (H2 «الإجراءات التالية»): 3–5 large link tiles (`.card` without an image, 88 px tall, a line icon, title 17 px 700, one muted line), chosen by phase and permission:
   - pre / vote: «مراجعة الأصوات المعلّقة» (held filter) · «تعديل مواعيد المراحل» (SiteConfig);
   - permits: «اعتماد ألعاب البطولة» (Games list `?status__exact=candidate`) · «فتح التسجيل» (SiteConfig);
   - registration: «قائمة المسجّلين» (Registrations by game) · «إضافة دعوة» (Invitation add) · «طباعة قوائم اللاعبين» (`/staff/print/players/`, superuser);
   - event: «إدخال النتائج» (`/staff/results/`) · «تسجيل الحضور» (`/staff/checkin/`) · «طباعة الشجرة» (`/staff/print/bracket/`) · «جدول المباريات العام» (`/bracket/`);
   - archive: «سجل التدقيق» (AuditLog).
   - Door users (no admin models) get only «تسجيل الحضور». Referees get «إدخال النتائج» and «طباعة الشجرة».
4. **Grouped model index** (H2 «كل الأقسام»): five groups, each a `.panel` with an H3 and rows linking to the changelist (plus «إضافة» where `has_add_permission`). Build it from `app_list` in the template by `object_name`, so permissions still come from Django:
   - «الفعالية»: SiteConfig, Game
   - «التصويت»: Ballot
   - «اللاعبون والتسجيل»: Player, Registration
   - «المباريات»: Match
   - «الدعوات والحضور»: Invitation
   - «النظام» (superuser only, collapsed in a `<details>`): User, Group, TOTPDevice, OutboxEmail, AuditLog, TierStat
5. Remove «آخر الإجراءات» (Recent actions). It shows the admin's own edits only and adds noise; the AuditLog is the real record.

Phone: the phase band, counts as a 2×2 grid, tiles as a single column, groups as a single column. Every tile is at least 56 px tall.

### 4.5 Admin lists (light touch, P1 only where Sara looks)

- Column headers come from Arabic `verbose_name` (4.1) for the fields in `list_display` of the six supervisor lists (Registration, Player, Ballot, Invitation, Match, AuditLog). Method columns get `@admin.display(description=CONTENT[...])`.
- Status columns render as small chips: `@admin.display` returning `format_html('<span class="chip chip-{}">{}</span>', css, label)`, styled by `staff-admin.css`.
- Everything else in lists and change forms (fieldsets, help texts) is P2.

### 4.6 Referee and door pages (`staff/base_staff.html`)

They are already good. Make one change: add the same staff top row as the admin (emblem, «لوحة الفعالية» link to `/staff/`, the signed-in user and logout), so Majed can get from results back to the staff home.

---

## 5. Priority

**P1 (do now; about two working days for one front-end engineer plus a half day of back-end):**

| Item | Why now | Rough effort |
|---|---|---|
| Tokens, `.cut`, chip, field, empty-state CSS (2.0, 2.5–2.7) | Everything else depends on them; it also fixes the 1.66:1 input borders | 3 h |
| Site header + nav + breadcrumbs on every public page; remove English funnel tags; hide `#` socials (2.1, 2.2) | Problem 1, the biggest gap against Prime, and visible on every page | 4 h |
| Page head partial + wide pages (2.2) | Problem 5 | 2 h |
| Card anatomy with titles below the image, plus state chips and the seat meter on register, home and bracket overview (2.3, 3.4, 3.6) | Problems 3 and 4; prevents a player clicking «سجّل الآن» on a full game without knowing it means the waitlist | 4 h |
| Vote page: card selection mark, aside with summary, sticky phone bar, segmented team question (3.1) | The vote is live now; this is the page most visitors see | 4 h |
| Vote done with the chosen game, and the results bars (3.2, 3.3) | Small; completes the vote flow | 2 h |
| Manage page: primary badge button, «البطولة» label, quiet withdraw (3.8) | A two-line fix to a confusing action | 0.5 h |
| Home: drop numerals from section tags, intentional countdown and schedule empty states, prize numerals out (3.10 items 2–5) | The owner named this decoration explicitly | 1.5 h |
| Staff: `USE_I18N=True`, Arabic login, admin chrome stylesheet, staff home with phase, counts and actions, grouping, Arabic model and status names (4.1–4.4) | Problem 2; the owner judges the admin by its first screen | 1 day |

**P2 (later, or skip if time is short):**

| Item | Why later |
|---|---|
| Bracket detail page head with image, fact strip and game tabs (3.5) | The tree already works and looks good; the header is polish. Do it before the event phase opens, not now |
| Registration form aside and progress bar (3.7), attend choice cards (3.9) | These phases are not live yet; build them once the shared pieces land, which makes them quick |
| Live updating of fact-strip numbers in `bracket-live.js` | The 30 s cache already keeps numbers close |
| Admin column headers for all models, change-form fieldsets, help texts (4.5 beyond the six lists) | Only admins see them; they are functional |
| Vote card images replaced with evocative, IP-free art | Waiting on the owner's decision (§8) |
| A timeline of event dates with states (Prime's vertical timeline) on home or bracket | Needs decided dates (DEC-01); building it now would show only «يُعلن قريبًا» |

---

## 6. New Arabic strings (proposals, to be added to `docs/content-ar.md` as `DRAFT — needs owner review`)

Existing keys are reused wherever they fit and are not repeated here. The arabic-editor should review this table before it is merged.

| Key | Text | Where |
|---|---|---|
| NAV-HOME | الرئيسية | site nav, breadcrumbs |
| NAV-REGISTER | التسجيل | site nav (registration phase) |
| NAV-BRACKET | المباريات | site nav (event/archive), breadcrumbs |
| NAV-ATTEND | بطاقة الحضور | site nav (while /attend/ is open) |
| NAV-LABEL | القائمة الرئيسية | `aria-label` of the site nav |
| CRUMBS-LABEL | مسار التنقل | `aria-label` of breadcrumbs |
| NAV-BACK-HOME | العودة إلى الرئيسية | vote done, attend success |
| CHIP-REG-OPEN | التسجيل مفتوح | card state chip |
| CHIP-WAITLIST | قائمة انتظار | card state chip |
| CHIP-FULL | اكتمل العدد | card state chip |
| CHIP-NOT-STARTED | لم تبدأ | bracket overview chip |
| CHIP-IN-PROGRESS | جارية | bracket overview chip |
| CHIP-FINISHED | انتهت | bracket overview/detail chip |
| CHIP-VOTE-CLOSED | انتهى التصويت | vote results chip |
| CHIP-CONFIRMED | اعتُمدت | vote results, confirmed games |
| CHIP-PICK | اختيارك | checked vote card |
| FACT-GAME | اللعبة | fact strip |
| FACT-PLATFORM | المنصة | fact strip |
| FACT-FORMAT | النظام | fact strip |
| FACT-FORMAT-1V1 | فردي — لاعب ضد لاعب | fact strip value, register cards |
| FACT-SEATS | المقاعد | fact strip |
| FACT-SEATS-LEFT | المقاعد المتاحة {left} من {seats} | card foot, register aside |
| FACT-PLAYERS | اللاعبون | bracket fact strip |
| FACT-MATCHES-DONE | المباريات المنتهية | bracket overview/detail, staff home |
| FACT-ROUND | الدور الحالي | bracket overview/detail |
| FACT-CHAMPION-TBA | يُحسم في النهائي | bracket fact strip before the final |
| FACT-TOURNAMENT | البطولة | manage page (replaces the plural label) |
| FACT-TBA | يُعلن قريبًا | any unknown fact value |
| VOTE-CLOSES | يغلق التصويت {date} | vote page chip |
| VOTE-STEP-GAME | اختر اللعبة | vote grid heading |
| VOTE-STEP-DETAILS | بياناتك | vote and register form panel heading |
| VOTE-SUMMARY-NONE | لم تختر لعبة بعد | vote selection summary |
| VOTE-SUMMARY-PICK | اخترت | label above the chosen game |
| VOTE-CHANGE | تغيير | vote summary link |
| VOTE-CONTINUE | متابعة | phone sticky bar button |
| VOTE-RULES-TITLE | قواعد الاحتساب | `<details>` summary on vote and results |
| VOTE-DONE-NEXT | تُعلن النتائج بعد إغلاق التصويت في {date}. | vote done |
| VOTE-DONE-NEXT-TBA | تُعلن النتائج بعد إغلاق التصويت. | vote done, no close date set |
| VOTE-RESULTS-COUNTED | الأصوات المحتسبة | results fact strip (split from VOTE-RESULTS-NOTE) |
| VOTE-RESULTS-HELD | قيد المراجعة أو المستبعدة | results fact strip |
| REG-STEP-CHOOSE | اختر البطولة | progress bar |
| REG-CTA-WAITLIST | انضم إلى قائمة الانتظار | register card when seats are full |
| REG-CHANGE-GAME | تغيير البطولة | register form aside |
| REG-PHONE-HINT | مثال: 05XXXXXXXX | help under the phone field |
| BADGE-OPEN | اعرض بطاقة الدخول | manage page and attend success, primary button |
| BRACKET-OPEN | عرض المباريات | bracket overview card action |
| BRACKET-EMPTY-TITLE | تُنشر شجرة المباريات بعد القرعة | bracket overview empty state |
| BRACKET-GAMES-LABEL | بطولات أخرى | `aria-label` of the game tabs |
| STAFF-SITE-HEADER | لوحة الفعالية | admin header, browser title |
| STAFF-HOME-TITLE | لوحة الفعالية | admin index title |
| STAFF-LOGIN-TITLE | دخول فريق التنظيم | staff login H1 |
| STAFF-LOGIN-NOTE | هذه الصفحة لفريق التنظيم فقط. | staff login |
| STAFF-LOGIN-USER | اسم المستخدم | staff login label |
| STAFF-LOGIN-PASS | كلمة المرور | staff login label |
| STAFF-LOGIN-CODE (replace English) | رمز التحقق | staff login label |
| STAFF-LOGIN-CODE-HINT | ستة أرقام من تطبيق المصادقة | staff login help |
| STAFF-LOGIN-SUBMIT | تسجيل الدخول | staff login button |
| STAFF-LOGIN-INVALID (replace English) | تحقّق من اسم المستخدم وكلمة المرور ورمز التحقق، ثم حاول مجددًا. | staff login error |
| STAFF-LOGIN-THROTTLED (replace English) | محاولات دخول خاطئة كثيرة. انتظر بضع دقائق ثم حاول مجددًا. | staff login error |
| STAFF-PHASE-NOW | المرحلة الحالية | staff home band |
| STAFF-PHASE-NEXT | المرحلة التالية: {phase} — {date} | staff home band |
| STAFF-PHASE-NEXT-UNSET | لم يُحدَّد موعدها | staff home band |
| PHASE-NAME-PRE | قبل الإطلاق | staff home |
| PHASE-NAME-VOTE | التصويت مفتوح | staff home |
| PHASE-NAME-PERMITS | بين التصويت والتسجيل | staff home |
| PHASE-NAME-REGISTRATION | التسجيل مفتوح | staff home |
| PHASE-NAME-EVENT | أيام الفعالية | staff home |
| PHASE-NAME-ARCHIVE | انتهت الفعالية | staff home |
| STAFF-EDIT-DATES | تعديل المواعيد | staff home button (superuser) |
| STAFF-COUNT-HELD | قيد المراجعة | staff home count |
| STAFF-COUNT-CONFIRMED | المؤكَّدون | staff home count |
| STAFF-COUNT-WAITLIST | قائمة الانتظار | staff home count |
| STAFF-COUNT-BADGES | بطاقات الحضور | staff home count |
| STAFF-COUNT-CHECKED-IN | دخلوا فعلًا | staff home count |
| STAFF-COUNT-OUTBOX | رسائل لم تُرسل | staff home count (superuser) |
| STAFF-NEXT-ACTIONS | الإجراءات التالية | staff home heading |
| STAFF-ACT-REVIEW-HELD | مراجعة الأصوات المعلّقة | staff home tile |
| STAFF-ACT-CONFIRM-GAMES | اعتماد ألعاب البطولة | staff home tile |
| STAFF-ACT-REGISTRATIONS | قائمة المسجّلين | staff home tile |
| STAFF-ACT-ADD-INVITE | إضافة دعوة | staff home tile |
| STAFF-ACT-PRINT-PLAYERS | طباعة قوائم اللاعبين | staff home tile |
| STAFF-ACT-PRINT-BRACKET | طباعة الشجرة | staff home tile |
| STAFF-ACT-PUBLIC-BRACKET | جدول المباريات العام | staff home tile |
| STAFF-ACT-AUDIT | سجل التدقيق | staff home tile |
| STAFF-ALL-SECTIONS | كل الأقسام | staff home heading |
| STAFF-GROUP-EVENT | الفعالية | admin group |
| STAFF-GROUP-VOTE | التصويت | admin group |
| STAFF-GROUP-PLAYERS | اللاعبون والتسجيل | admin group |
| STAFF-GROUP-MATCHES | المباريات | admin group |
| STAFF-GROUP-INVITES | الدعوات والحضور | admin group |
| STAFF-GROUP-SYSTEM | النظام | admin group (superuser) |
| STAFF-VIEW-SITE | عرض الموقع | admin top row |
| MODEL-* (one row per model, singular and plural) | e.g. Registration: تسجيل / التسجيلات · Player: لاعب / اللاعبون · Ballot: صوت / الأصوات · Invitation: دعوة / الدعوات · Match: مباراة / المباريات · Game: لعبة / الألعاب · SiteConfig: إعدادات الفعالية / إعدادات الفعالية · AuditLog: سجل / سجل التدقيق · OutboxEmail: رسالة بريد / رسائل البريد | admin verbose names |
| STATUS-BALLOT-* | محتسب · قيد المراجعة · مستبعد | Ballot.Status labels |
| STATUS-MATCH-* | لم تُلعب بعد (reuse MATCH-PENDING) · انتهت · انسحاب (reuse MATCH-FORFEIT) | Match.Status labels |
| STATUS-GAME-* | مرشّحة · معتمدة · ملغاة | Game.Status labels |

---

## 7. Acceptance checks (a tester can run each one)

Use a real browser at **1440×900 and 390×844**, plus one run with JS disabled and one with `prefers-reduced-motion: reduce`.

Navigation and shared pieces
1. On `/`, `/vote/`, `/vote/results/`, `/register/`, `/register/<slug>/`, `/r/<token>/`, `/bracket/`, `/bracket/<slug>/`, `/attend/` and `/privacy/`, the same header appears with the brand, the nav and one phase CTA. The item for the current page has `aria-current="page"` and a visible accent underline.
2. At 390 px the nav is one row that scrolls sideways; no nav item wraps to a second line, and each item is ≥ 44 px tall. Nothing overlaps the «2» badge.
3. No page shows the English tags VOTE / REGISTER / LIVE BRACKET / MY SEAT / ATTEND / RESULTS.
4. `curl -sI` on `/` and `/bracket/`: no `Set-Cookie`. `curl -s` on both: no `csrfmiddlewaretoken`, and the HTML is identical for two different cookie jars.
5. Every text input, select and checkbox border measures ≥ 3:1 against its background (#5B6E92 on #0D1626 = 3.53:1).
6. Tab through any card list: the focus ring is visible **inside** every cut-corner card and button (screenshot evidence for one card and one CTA).
7. With reduced motion: no card lift, no image zoom, no ticker movement, no pulsing dot.
8. Footer: no link has `href="#"`.

Vote
9. At 1440, choosing a card updates the aside summary to that game's name and image without a reload; the aside stays visible while scrolling the 14 cards.
10. At 390, after choosing, a bottom bar shows «اخترت: {game}»; «متابعة» scrolls to the fields. With JS off, the bar is absent and the form still submits.
11. No native white radio circle is visible on any card. The checked card shows the accent mark, a 2px accent ring and «اختيارك». Arrow keys move between cards (native radio behaviour kept).
12. On no card does the Arabic title overlap text in the image (titles are in the body below the image).
13. Submitting without a game shows the error near the aside (or above the grid without JS) and keeps the other entered values.
14. The done page shows the chosen game's name. A duplicate vote shows VOTE-DUP and **no** game name.
15. `/vote/results/` (8133 demo) shows bars ordered by votes; the bar width of the top game is 100% and the others are proportional; confirmed games carry «اعتُمدت».

Registration and attend
16. `/register/` (8132 demo): Rocket League and FIFA show «قائمة انتظار» and the action «انضم إلى قائمة الانتظار»; Call of Duty shows «التسجيل مفتوح» and «المقاعد المتاحة 5 من 16». No card shows «المقاعد: 0».
17. No «1/2» or «2/2» badge appears anywhere; the two-part progress bar labels the current step with `aria-current="step"`.
18. `/r/<manage_confirmed>/`: «اعرض بطاقة الدخول» is a filled primary button; the label reads «البطولة»; the withdraw control is the last element and visually quieter than the badge button.
19. `/attend/`: the org field is hidden for «زائر» and shown for «عارض (بوث)» with JS off (CSS `:has`).

Bracket
20. `/bracket/` (8133 demo): each card shows a state chip, «المباريات المنتهية n / 15», a meter and the current round; Rocket League (final played in the demo) shows «انتهت» and «البطل RedSeaAce».
21. At 1440, `/bracket/` has no content column narrower than 1000 px; cards span the `.wrap` width.
22. (P2) `/bracket/<slug>/` shows the image head, fact strip and game tabs; the current game's tab has `aria-current="page"`; the tree below is unchanged (compare with `shots/bdetail-1440.png`).

Home
23. No «01 ·», «02 ·», «03 ·» or «04 ·» text anywhere on `/`.
24. With `event_start_date` empty: no «--» cells; one chip reads «يُعلن التاريخ قريبًا».
25. Schedule with no rows: one empty-state panel, no day tabs and no «--:--».
26. Prizes: no large 1/2/3 numerals; no prize amount appears unless one is set in data.

Staff
27. `/staff/login/` is Arabic, RTL, dark and on-brand at both widths; no "Django administration" text; the code field shows `inputmode="numeric"`. A wrong password shows the Arabic STAFF-LOGIN-INVALID.
28. `/staff/` as the superuser in each demo phase shows the correct phase name, the next phase and date, phase-relevant counts that match the database (spot-check: 8133 Registrations confirmed = 43), and 3–5 action tiles that open the right pages.
29. `/staff/` as a supervisor shows counts and groups but no «النظام» group, no SiteConfig, no outbox count and no superuser-only tiles. As a door user it shows only «تسجيل الحضور».
30. No admin page shows "Django administration", "Site administration", "CORE", "OTP_TOTP" or English status values ("Confirmed", "Held for review") in the six supervisor lists.
31. The admin at 390 px is usable without the sidebar: the staff home lists every section; breadcrumbs lead back.
32. `pytest` passes after `USE_I18N = True`, with test expectations updated only where they asserted English admin or validation text (list them in the PR).

---

## 8. Decisions only the owner can take

1. **Vote images.** The 14 vote cards (added 2026-12-16) use official key art with game logos. `docs/frontend.md` says card art must evoke the game without its IP. Either keep official art (and someone confirms the right to use it on a public event site), or replace it with graded, logo-free images like the original three. The new card layout works with either.
2. **The new Arabic strings in §6**, especially the visible ones: nav labels, «قائمة انتظار», «انضم إلى قائمة الانتظار», «اعرض بطاقة الدخول», «لوحة الفعالية», «دخول فريق التنظيم» and the phase names.
3. **English section words on the home page.** This spec drops the numbers and keeps the words (TOURNAMENTS, ZONES). If he wants no English decoration at all, remove the tags entirely; that is a one-line change.
4. **Site name in the header** (DEC-02: «يوم الرياضات الإلكترونية» vs the logo's «تجمع الرياضات الإلكترونية»). The shared header makes this visible on every page, so settle it before P1 ships.
