# Arabic Content — Single Source of Truth

Source for KEEP strings: `reference/prototype.html` (the **content reference**). Every
user-facing string in templates comes from this file, **copied exactly**. Status values:

- **KEEP** — exact text from `reference/prototype.html`, reuse verbatim (character for character).
- **REPLACE** — prototype text that encodes the old format (4 tournaments / 1 day / 32 seats /
  teams); owner must supply new copy. The old text is kept for reference only — do not ship it.
- **APPROVED** — supplied or approved by the owner; ship as-is.
- **DRAFT** — proposed by the AI assistant; **needs owner review before shipping**.
- **TODO** — needed, no text yet.

AI assistants: never invent or alter Arabic silently. Add new rows as DRAFT and flag them.

## Site name, brand, footer

| Key | Text | Status |
|---|---|---|
| SITE-NAME | يوم الرياضات الإلكترونية | KEEP (pending DEC-02) |
| BRAND | يوم الرياضات الإلكترونية | KEEP — prototype renders it as «يوم» + emphasized «الرياضات الإلكترونية» |
| FOOTER-1 | يوم الرياضات الإلكترونية · الرياض | KEEP |
| FOOTER-2 | الرعاة والشركاء: تضاف الشعارات هنا | KEEP (placeholder until sponsor logos exist) |
| LOGO-TITLE | تجمع الرياضات الإلكترونية | DRAFT — needs owner review. Copied from the owner-supplied event logo (2026-10-21); header logo lockup. Differs from SITE-NAME → resolve with DEC-02 |
| LOGO-SUB | الجامعة العربية المفتوحة | DRAFT — needs owner review. Copied from the event logo (the flat logo file spells it «المفتوحه»; the colour version «المفتوحة» is used) |

## Navigation

| Key | Text | Status |
|---|---|---|
| NAV | البطولات · المناطق · الجدول · الجوائز · الأسئلة · التسجيل | KEEP |
| NAV-VOTE | التصويت | DRAFT (add during vote phase) |

## Hero

| Key | Text | Status |
|---|---|---|
| HERO-TITLE | يوم الرياضات الإلكترونية | KEEP (glitch effect splits it: «يوم» + «الرياضات الإلكترونية») |
| HERO-TEXT | يوم كامل من البطولات، اللعب الحر، وتجارب الواقع الافتراضي. تعال بفريقك أو لوحدك، ونافس على المسرح الرئيسي أمام الجمهور. | REPLACE — "one full day" and "with your team"; event is 3 days, 1v1 only |
| HERO-BTN-1 | سجّل الآن | KEEP (registration phase; vote phase uses HERO-BTN-VOTE) |
| HERO-BTN-VOTE | صوّت الآن | DRAFT |
| HERO-BTN-2 | جدول اليوم | REPLACE — one-day wording (suggest: جدول الفعالية — DRAFT) |
| HERO-STAT-1 | 4 / بطولات رئيسية | REPLACE — new: 3 / بطولات (DRAFT) |
| HERO-STAT-2 | 6 / مناطق تجربة | KEEP (zones unchanged) |
| HERO-STAT-3 | 10 / ساعات متواصلة | REPLACE — new: 3 / أيام (DRAFT) |
| HERO-3D-HINT | اسحب يد التحكم لتدويرها | KEEP (depends on final 3D scene subject — DEC-15) |
| HERO-3D-ARIA | مجسم ثلاثي الأبعاد ليد تحكم على منصة مضيئة وحولها سماعة ومفاتيح وجواهر عائمة | KEEP (depends on final 3D scene — DEC-15) |
| HUD labels | PRESS START ▶ · P1 READY | KEEP (English; new design may restyle) |

## Section headings and eyebrow labels

| Key | Text | Status |
|---|---|---|
| SEC-GAMES | البطولات | KEEP |
| SEC-GAMES-LEAD | أربع بطولات بنظام خروج المغلوب، والنهائيات كلها على المسرح الرئيسي. | REPLACE — "four"; new: ثلاث بطولات بنظام خروج المغلوب، والنهائيات كلها على المسرح الرئيسي. (DRAFT) |
| SEC-ZONES | مناطق الفعالية | KEEP |
| SEC-SCHEDULE | جدول اليوم | REPLACE — one-day wording (suggest: جدول الفعالية — DRAFT) |
| SEC-PRIZES | الجوائز | KEEP |
| SEC-RULES | قواعد المشاركة | KEEP |
| SEC-FAQ | أسئلة متكررة | KEEP |
| SEC-JOIN | احجز مقعدك في البطولة | KEEP |
| Eyebrows | SELECT TOURNAMENT · WORLD MAP · STAGES · LOOT · RULES · HELP · JOIN GAME | KEEP (English; new design may restyle) |

## Tournaments section

Prototype cards (REPLACE — old format, reference only):

| Game | Tag | Description | Facts |
|---|---|---|---|
| كرة القدم | FOOTBALL · 1v1 | مواجهات فردية سريعة، كل مباراة شوطين. | المقاعد: 32 · المنصة: PS5 |
| القتال | FIGHTING · 1v1 | أفضل من ثلاث جولات، والنهائي أفضل من خمس. | المقاعد: 32 · المنصة: PS5 |
| التصويب الجماعي | SHOOTER · 5v5 | فرق من خمسة لاعبين، والتواصل بينهم يحسم النتيجة. | الفرق: 8 · المنصة: PC |
| سباق السيارات | RACING · SIM | أسرع لفة على مقاعد المحاكاة تتأهل للنهائي. | المقاعد: مفتوحة · المنصة: SIM RIG |

Reusable card labels (KEEP): المقاعد · المنصة

New cards (game names come from the DB; display names DRAFT, pending vote + owner wording):

Note (2026-12-20, plain English): the 14 GAME rows below other than GAME-PUBGM match the 14 titles in `core/management/commands/seed_demo.py` `GAMES` (Arabic name exact, English name equal to the seed's `name_en` in capitals). The vote page lists whatever games the database marks as candidates, so a production database can differ from the seed. The suffix "1v1 — 16 players" is wrong for the team titles (Counter-Strike 2, Dota 2, League of Legends, Overwatch 2, Valorant): owner decision 3 in `docs/reviews/2026-12-16/README.md`. The Arabic is left unchanged here.

| Key | Text | Status |
|---|---|---|
| GAME-RL | روكيت ليج — ROCKET LEAGUE — 1v1 — 16 لاعبًا | DRAFT |
| GAME-FIFA | فيفا — EA SPORTS FC 26 — 1v1 — 16 لاعبًا | DRAFT |
| GAME-COD | كول أوف ديوتي — CALL OF DUTY: BLACK OPS 7 — 1v1 — 16 لاعبًا | DRAFT |
| GAME-TEKKEN | تيكن — TEKKEN 8 — 1v1 — 16 لاعبًا | DRAFT |
| GAME-VAL | فالورانت — VALORANT — 1v1 — 16 لاعبًا | DRAFT |
| GAME-CS2 | كاونتر سترايك 2 — COUNTER-STRIKE 2 — 1v1 — 16 لاعبًا | DRAFT |
| GAME-DOTA | دوتا 2 — DOTA 2 — 1v1 — 16 لاعبًا | DRAFT |
| GAME-LOL | ليج أوف ليجيندز — LEAGUE OF LEGENDS — 1v1 — 16 لاعبًا | DRAFT |
| GAME-SF6 | ستريت فايتر 6 — STREET FIGHTER 6 — 1v1 — 16 لاعبًا | DRAFT |
| GAME-FN | فورتنايت — FORTNITE — 1v1 — 16 لاعبًا | DRAFT |
| GAME-PUBGM | ببجي موبايل — PUBG MOBILE — 1v1 — 16 لاعبًا | RETIRED — not on the ballot: `seed_demo.py` dropped it from its game list on 2026-12-16 (`RETIRED_SLUGS`). Kept for reference; delete the row unless the owner brings the game back |
| GAME-OW2 | أوفرواتش 2 — OVERWATCH 2 — 1v1 — 16 لاعبًا | DRAFT |
| GAME-SMASH | سوبر سماش برذرز — SUPER SMASH BROS. ULTIMATE — 1v1 — 16 لاعبًا | DRAFT |
| GAME-GGST | قيلتي قير سترايف — GUILTY GEAR -STRIVE- — 1v1 — 16 لاعبًا | DRAFT |
| GAME-FF | فيتل فيوري — FATAL FURY: CITY OF THE WOLVES — 1v1 — 16 لاعبًا | DRAFT |
| SEATS-LEFT | المقاعد المتبقية: {n} | DRAFT |
| SEATS-FULL | اكتملت المقاعد — يمكنك الانضمام إلى قائمة الانتظار | DRAFT |

## Zones (all KEEP — exact prototype text)

| Zone | Description |
|---|---|
| المسرح الرئيسي | شاشة عرض كبيرة، معلّق مباشر، ومدرجات للجمهور. |
| ساحة البطولات | محطات لعب مجهزة للأدوار التمهيدية مع حكّام. |
| اللعب الحر | أجهزة مفتوحة للجميع طوال اليوم بدون تسجيل. |
| الواقع الافتراضي | تجارب VR قصيرة بالدور، مع مشرف لكل محطة. |
| ركن الريترو | ألعاب كلاسيكية وأجهزة أركيد لمن يحب القديم. |
| معرض المجسمات | مجسمات مطبوعة بتقنية ثلاثية الأبعاد وركن للتصوير. |

Note for owner: «طوال اليوم» in اللعب الحر is one-day wording — review for the 3-day event.

## Schedule

Prototype single-day schedule (REPLACE as a set — event is 3 days; keep as tone reference):

| Time | Item | Description |
|---|---|---|
| 12:00 | فتح الأبواب وتأكيد الحضور | استلام البطاقات وتوزيع اللاعبين على المحطات. |
| 13:00 | الافتتاح | كلمة ترحيب وعرض افتتاحي على المسرح. |
| 13:30 | الأدوار التمهيدية | تنطلق البطولات الأربع بالتوازي في ساحة البطولات. |
| 16:30 | استراحة ومسابقات الجمهور | تحديات سريعة وسحوبات على جوائز فورية. |
| 17:30 | نصف النهائي | تنتقل المباريات إلى المسرح الرئيسي مع تعليق مباشر. |
| 20:00 | النهائيات | نهائي كل بطولة واحدًا تلو الآخر. |
| 21:30 | التتويج والختام | تسليم الكؤوس والجوائز وصورة جماعية. |

| Key | Text | Status |
|---|---|---|
| SCHEDULE-NOTE | الجدول مقترح، والتاريخ والمكان يُعلنان عند اعتمادهما. | KEEP |
| SCHEDULE-3DAY | — | TODO (owner; depends on DEC-01 + permits) |

## Prizes (KEEP — exact prototype text; values TODO per DEC-13)

| Place | Text |
|---|---|
| المركز الأول | كأس البطولة، ميدالية ذهبية، والجائزة الكبرى. |
| المركز الثاني | ميدالية فضية وجائزة قيّمة. |
| المركز الثالث | ميدالية برونزية وجائزة. |
| أفضل لاعب في اليوم | يختاره الحكّام من كل البطولات. |

| Key | Text | Status |
|---|---|---|
| PRIZES-3D-ARIA | مجسم ثلاثي الأبعاد لكأس ذهبي يدور تحت أضواء المسرح | KEEP (depends on final 3D scene — DEC-15) |
| HUD-WINNER | WINNER | KEEP (English) |

Note for owner: «أفضل لاعب في اليوم» may need rewording for a 3-day event.

## Rules

| Text | Status |
|---|---|
| الحضور قبل موعد مباراتك بربع ساعة، والتأخر يعني خسارة المباراة. | KEEP |
| قرار الحكم نهائي في كل الخلافات. | KEEP |
| يُسمح بإحضار يد التحكم أو السماعة الخاصة بك. | KEEP |
| الروح الرياضية شرط، وأي إساءة تعني الاستبعاد. | KEEP |
| يمنع استخدام أي برامج أو أدوات غش. | KEEP |
| لكل لاعب بطولتان كحد أقصى حتى لا تتعارض المواعيد. | **REPLACE** — rule is now ONE: يمكن لكل لاعب التسجيل في بطولة واحدة فقط لإتاحة الفرصة لأكبر عدد من اللاعبين. (DRAFT) |

## FAQ (exact prototype text)

| Question | Answer | Status |
|---|---|---|
| هل أقدر أحضر كمتفرج فقط؟ | نعم. منطقة اللعب الحر والواقع الافتراضي وركن الريترو مفتوحة للجميع، والمدرجات متاحة لمتابعة النهائيات. | KEEP |
| ما عندي فريق، كيف أشارك في البطولة الجماعية؟ | سجّل كلاعب فردي واختر البطولة الجماعية، ونجمعك مع لاعبين آخرين قبل الفعالية. | REPLACE — no team tournament (all 1v1); suggest removing this entry |
| هل الأجهزة متوفرة؟ | كل الأجهزة والشاشات متوفرة في الموقع. أحضر ملحقاتك الخاصة فقط لو تفضّلها. | KEEP |
| متى يغلق التسجيل؟ | يغلق عند اكتمال المقاعد في كل بطولة، فالأولوية للأسبق. | KEEP |

## Join section

| Key | Text | Status |
|---|---|---|
| JOIN-TITLE | احجز مقعدك في البطولة | KEEP |
| JOIN-TEXT | المقاعد محدودة لكل بطولة. جهّز اسمك، اسم اللاعب (Gamer Tag)، والبطولة التي تريدها. | KEEP |
| JOIN-BTN | رابط التسجيل يضاف هنا | REPLACE — prototype placeholder; real CTA is HERO-BTN-1 (سجّل الآن) linking to /register/ |

## Vote flow (all DRAFT — owner review required; counting-rules text also DEC-03)

| Key | Text |
|---|---|
| VOTE-TITLE | صوّت لاختيار ألعاب البطولات | DRAFT — needs owner review (wording edited 2026-12-07) |
| VOTE-INSTR | اختر لعبة واحدة من القائمة. صوت واحد لكل شخص. | DRAFT — needs owner review (vote redefined 2026-12-16: one game, one vote per person) |
| VOTE-FIELD-EMAIL | البريد الإلكتروني | DRAFT — needs owner review (added 2026-12-16; required on the vote form) |
| VOTE-TEAM-Q | هل لديك فريق؟ | DRAFT — needs owner review (added 2026-12-16; asked on every ballot) |
| VOTE-TEAM-YES | نعم، لدي فريق | DRAFT — needs owner review (added 2026-12-16) |
| VOTE-TEAM-NO | لا | DRAFT — needs owner review (added 2026-12-16) |
| VOTE-TEAM-SIZE | عدد أعضاء الفريق | DRAFT — needs owner review (added 2026-12-16; required when the answer is «نعم»; options 2–5) |
| VOTE-CONSENT | أوافق على معالجة اسمي ورقم جوالي وبريدي الإلكتروني للتأكد من أن كل شخص يصوّت مرة واحدة، وفق سياسة الخصوصية | DRAFT — needs owner review (A2, 2026-12-20, privacy-compliance content, arabic-editor wording: checkbox on the vote form only, wired in voting/forms.py; REG-CONSENT stays for registration and /attend/. Reason: consent must name its purpose (PDPL Implementing Regulation art. 11(1)(b), one consent per purpose 11(1)(e)); «لأغراض تنظيم الفعالية» did not say why the vote stores identity) |
| VOTE-SUBMIT | إرسال الصوت |
| VOTE-DONE | تم تسجيل صوتك، شكرًا لمشاركتك. | DRAFT — needs owner review (wording edited 2026-12-07) |
| VOTE-HELD-SAME-PAGE | (held ballots see VOTE-DONE — no separate message) |
| VOTE-DUP | لقد شاركت في التصويت مسبقًا. |
| VOTE-CLOSED | انتهى التصويت. تابعنا لمعرفة الألعاب المختارة. | DRAFT — needs owner review (wording edited 2026-12-07) |
| VOTE-RULES | قواعد الاحتساب: صوت واحد لكل شخص. تُرصد الأصوات المشبوهة آليًا وتُراجع، وقد تُستبعد الأصوات المكررة أو الصادرة عن برامج آلية. نتيجة التصويت استرشادية وتساعد المنظمين في اختيار الألعاب، وقرار المنظمين نهائي. | DRAFT — needs owner review (wording edited 2026-12-07) |
| VOTE-RESULTS-TITLE | نتائج التصويت |
| VOTE-RESULTS-NOTE | الأصوات المحتسبة: {counted} · الأصوات قيد المراجعة أو المستبعدة: {held} | DRAFT — needs owner review (wording edited 2026-12-07) |

## Registration flow (all DRAFT)

| Key | Text |
|---|---|
| REG-TITLE | التسجيل في البطولة |
| REG-CHOOSE | اختر بطولتك — يمكنك التسجيل في بطولة واحدة فقط |
| REG-FIELD-NAME | الاسم الكامل |
| REG-FIELD-PHONE | رقم الجوال |
| REG-FIELD-EMAIL | البريد الإلكتروني (اختياري — نرسل إليه رابط إدارة التسجيل) |
| REG-FIELD-GAMERTAG | {game_player_id_label} |
| REG-CONSENT | أوافق على سياسة الخصوصية ومعالجة بياناتي لأغراض تنظيم الفعالية |
| REG-SUBMIT | تأكيد التسجيل |
| REG-OK-CONFIRMED | تم تأكيد تسجيلك في {game} | DRAFT — needs owner review (wording edited 2026-12-07) |
| REG-OK-WAITLIST | اكتملت المقاعد — تمت إضافتك إلى قائمة الانتظار (ترتيبك: {n}) |
| REG-SAVE-LINK | احفظ هذا الرابط لإدارة تسجيلك: |
| REG-COPY-LINK | نسخ الرابط | DRAFT — needs owner review (rehearsal 2026-12-07) |
| REG-LINK-COPIED | تم نسخ الرابط | DRAFT — needs owner review (rehearsal 2026-12-07) |
| REG-LINK-EMAILED | أرسلنا رابط إدارة التسجيل إلى بريدك الإلكتروني أيضًا. |
| REG-DUP-TOURNAMENT | لديك تسجيل قائم بالفعل — يمكن لكل لاعب التسجيل في بطولة واحدة فقط |
| REG-FULL | اكتملت المقاعد وقائمة الانتظار لهذه البطولة |
| REG-RATE-LIMITED | وصلنا عدد كبير من محاولات التسجيل من هذا الجهاز أو هذه الشبكة — يُرجى المحاولة لاحقًا، أو التواصل مع المنظمين. | DRAFT — needs owner review (added 2026-11-13: app-side registration rate limit, HTTP 429) |
| REG-CLOSED | التسجيل مغلق حاليًا |
| ERR-REQUIRED | هذا الحقل مطلوب | DRAFT — needs owner review (2026-12-07: registration form, empty required field) |
| ERR-EMAIL-INVALID | أدخل بريدًا إلكترونيًا صحيحًا | DRAFT — needs owner review (2026-12-07: registration form, bad email) |
| ERR-MAX-LENGTH | الحد الأقصى {max} حرفًا | DRAFT — needs owner review (2026-12-07: registration form, text too long; {max} = the field's limit) |
| ERR-INVALID-VALUE | القيمة المُدخلة غير صالحة | DRAFT — needs owner review (2026-12-07: registration form, characters Django rejects (null byte)) |
| ERR-CONSENT-REQUIRED | يجب الموافقة على سياسة الخصوصية للمتابعة | DRAFT — needs owner review (2026-12-07: consent box not ticked) |
| REG-WITHDRAW | الانسحاب من البطولة |
| REG-WITHDRAW-CONFIRM | هل تريد الانسحاب من البطولة؟ إن كان لك مقعد مؤكَّد فسينتقل إلى أول لاعب في قائمة الانتظار. | DRAFT — needs owner review (wording edited 2026-12-07) |
| REG-WITHDRAWN | تم انسحابك. نراك في منطقة اللعب الحر. | DRAFT — needs owner review (wording edited 2026-12-07) |

## Email: manage link (all DRAFT)

| Key | Text |
|---|---|
| EMAIL-STATUS-CONFIRMED | مؤكد | DRAFT — needs owner review (2026-12-07: fills {status} in EMAIL-MANAGE-BODY; was the English "Confirmed") |
| EMAIL-STATUS-WAITLISTED | في قائمة الانتظار | DRAFT — needs owner review (2026-12-07: fills {status} in EMAIL-MANAGE-BODY; was the English "Waitlisted") |
| EMAIL-STATUS-WITHDRAWN | منسحب | DRAFT — needs owner review (2026-12-07: {status} when staff regenerate the link for a withdrawn player) |
| EMAIL-STATUS-REMOVED | مستبعد | DRAFT — needs owner review (2026-12-07: same, for a player removed by staff) |
| EMAIL-MANAGE-SUBJECT | رابط إدارة تسجيلك — {site_name} |
| EMAIL-MANAGE-BODY | أهلًا {name}، تم استلام تسجيلك في بطولة {game}. حالة التسجيل: {status}. لإدارة تسجيلك أو الانسحاب، استخدم هذا الرابط الخاص بك ولا تشاركه مع أحد: {manage_url} |

## Bracket / results (all DRAFT)

| Key | Text |
|---|---|
| BRACKET-TITLE | جدول المباريات والنتائج |
| ROUND-1 | دور الـ16 |
| ROUND-2 | ربع النهائي |
| ROUND-3 | نصف النهائي |
| ROUND-4 | النهائي |
| MATCH-PENDING | لم تُلعب بعد |
| MATCH-FORFEIT | انسحاب |
| MATCH-BYE | تأهّل مباشر | DRAFT — needs owner review (rehearsal 2026-12-07; shown instead of MATCH-FORFEIT when the opponent slot can never be filled) |
| CHAMPION | البطل |

## Invitations / check-in

| Key | Text | Status |
|---|---|---|
| INVITE-TITLE | دعوة خاصة — تجمع الرياضات الإلكترونية | DRAFT |
| INVITE-BODY | يسعدنا دعوتكم لحضور الفعالية. يُرجى إبراز رمز الدعوة عند البوابة. | DRAFT |
| CHECKIN-OK | تم تأكيد الحضور — أهلًا وسهلًا | APPROVED (owner, 2026-10) |
| CHECKIN-ALREADY | سُجّل الحضور مسبقًا ({time}) | DRAFT — needs owner review (wording edited 2026-12-07) |
| CHECKIN-INVALID | رمز غير صالح | DRAFT — needs owner review (wording edited 2026-12-07) |

## Strings found in code but missing from this doc (all DRAFT — flagged 2026-12-07 QA audit)

Text is exactly what the site shows today; nothing was changed.

| Key | Text | Status |
|---|---|---|
| TICKER-1 | 16 لاعبًا لكل بطولة | DRAFT — needs owner review (was in code, not in doc). Home ticker, core/content.py `TICKER[0]` · wording edited 2026-12-07 |
| TICKER-2 | النهائيات على المسرح الرئيسي | DRAFT — needs owner review (was in code, not in doc). `TICKER[1]` |
| TICKER-3 | الدخول للجمهور مجاني | DRAFT — needs owner review (was in code, not in doc). `TICKER[2]` |
| DAY-1 | اليوم الأول | DRAFT — needs owner review (was in code, not in doc). Schedule day heading, `DAY_1` · wording edited 2026-12-07 |
| DAY-2 | اليوم الثاني | DRAFT — needs owner review (was in code, not in doc). `DAY_2` · wording edited 2026-12-07 |
| DAY-3 | اليوم الثالث — النهائيات | DRAFT — needs owner review (was in code, not in doc). `DAY_3` · wording edited 2026-12-07 |
| SCHEDULE-ROW-TBA | تُعلن الفقرات لاحقًا | DRAFT — needs owner review (was in code, not in doc). Schedule row placeholder, `SCHEDULE_ROW_TBA` · wording edited 2026-12-07 |
| CHIP-KNOCKOUT | خروج المغلوب | DRAFT — needs owner review (was in code, not in doc). Game-card chip; was a literal in home.html, now `CHIP_KNOCKOUT` |
| HERO-TITLE-LEAD | يوم | DRAFT — needs owner review (was in code, not in doc). First word of the home h1; with HERO-TITLE-HL it spells BRAND. Was a literal in home.html, now `HERO_TITLE_LEAD` |
| HERO-TITLE-HL | الرياضات الإلكترونية | DRAFT — needs owner review (was in code, not in doc). Highlighted part of the home h1 (BRAND is «يوم» + this). Now `HERO_TITLE_HL` |

## Strings added during the build (all DRAFT — flagged for owner review 2026-10-20)

| Key | Text | Where used |
|---|---|---|
| HERO-TEXT (new draft) | ثلاثة أيام من المنافسات الفردية في ثلاث بطولات، مع منطقة للعب الحر وتجارب واقع افتراضي. نافس على المسرح الرئيسي أمام الجمهور. | hero paragraph (replaces the 1-day/teams text) · DRAFT — needs owner review (wording edited 2026-12-07) |
| HERO-BTN-SCHEDULE / SEC-SCHEDULE | جدول الفعالية | hero button + schedule heading |
| SEC-GAMES-LEAD (new draft) | ثلاث بطولات بنظام خروج المغلوب، والنهائيات كلها على المسرح الرئيسي. | games section lead ("three" instead of "four") |
| HERO-STATS (new draft) | 3 بطولات · 6 مناطق تجربة · 3 أيام | hero stats (middle one is KEEP) |
| SCHEDULE-TBA | يُعلن جدول الأيام الثلاثة قريبًا. | schedule placeholder until DEC-01 |
| RULE-ONE-TOURNAMENT | يمكن لكل لاعب التسجيل في بطولة واحدة فقط لإتاحة الفرصة لأكبر عدد من اللاعبين. | rules list (replaces the two-tournament rule) |
| REG-LINK-EXISTING | استخدم رابط الإدارة الذي حصلت عليه سابقًا، أو تواصل مع المنظمين إذا فقدته. | re-registration success page |
| STAFF-RESULTS-TITLE | إدخال النتائج | referee results page |
| STAFF-CHECKIN-TITLE | تسجيل الحضور | door-staff page |
| STAFF-SEARCH | بحث | door-staff guest search |
| STAFF-SIGNED-IN | مسجّل الدخول باسم {user} | DRAFT — needs owner review (staff bar) |
| STAFF-LOGOUT | تسجيل الخروج | DRAFT — needs owner review (staff bar) |
| STAFF-LOGIN-INVALID | (English) Please enter the correct username, password, and authentication code for a staff account. All fields may be case-sensitive. | DRAFT — needs owner review. Staff login failure message (core/staff_login.py); the staff admin is English (USE_I18N=False), hence no Arabic · wording edited 2026-12-07 |
| STAFF-LOGIN-THROTTLED | (English) Too many failed sign-in attempts. Please wait a few minutes and try again. | DRAFT — needs owner review. Staff login throttle message (core/staff_login.py) |
| STAFF-LOGIN-CODE | (English) Authentication code (6 digits from your authenticator app): | DRAFT — needs owner review. Label of the code field on the staff login page (core/staff_login.py, templates/core/staff_login.html) |
| STAFF-MATCH | مباراة {n} | DRAFT — needs owner review (results: match label inside a round) |
| STAFF-PICK-WINNER | اختر الفائز | DRAFT — needs owner review (results) |
| STAFF-SCORE | النتيجة (اختياري) | DRAFT — needs owner review (results: score field label) |
| STAFF-SAVE-RESULT | حفظ النتيجة | DRAFT — needs owner review (results: submit button) |
| STAFF-RESULT-SAVED | تم حفظ النتيجة — الفائز: {winner} | DRAFT — needs owner review (results: confirmation) · wording edited 2026-12-07 |
| STAFF-NO-PENDING | لا توجد مباريات بانتظار نتيجة حاليًا | DRAFT — needs owner review (results: empty state) |
| STAFF-ALL-GAMES | كل الألعاب | DRAFT — needs owner review (results: game filter) |
| STAFF-ERR-WINNER | اختر أحد اللاعبَين قبل الحفظ | DRAFT — needs owner review (results: validation) |
| STAFF-ERR-SAVE | تعذّر حفظ النتيجة — حدّث الصفحة وحاول مجددًا | DRAFT — needs owner review (results: save failed (e.g. already entered)) |
| STAFF-TOKEN | رمز الدعوة أو البطاقة أو الرابط | DRAFT — needs owner review (check-in: manual entry label) · wording edited 2026-12-07 |
| STAFF-LOOKUP | تحقّق من الرمز | DRAFT — needs owner review (check-in: look up before confirming) · wording edited 2026-12-07 |
| STAFF-VERIFY-ID | تحقّق من الهوية قبل التأكيد | DRAFT — needs owner review (check-in: reminder on the guest card) · wording edited 2026-12-07 |
| STAFF-CONFIRM-CHECKIN | تأكيد الحضور | DRAFT — needs owner review (check-in: confirm button) |
| STAFF-CHECKED-BY | بواسطة {user} | DRAFT — needs owner review (check-in: who checked the guest in) |
| STAFF-SEARCH-HINT | ابحث باسم الضيف أو الجهة | DRAFT — needs owner review (check-in: search field) |
| STAFF-NO-RESULTS | لا توجد نتائج مطابقة | DRAFT — needs owner review (check-in: empty search) |
| STAFF-SELECT | اختيار | DRAFT — needs owner review (check-in: pick a guest from the list) |
| STAFF-NEXT-GUEST | التالي | DRAFT — needs owner review (check-in: back to an empty form) · wording edited 2026-12-07 |
| BRACKET-AUTO | يتحدّث الجدول تلقائيًا | DRAFT — needs owner review (live badge on /bracket/<game>/) |
| MATCH-NO | م{n} | DRAFT — match number badge on the bracket (1–15), from the owner-side bracket mock-up |
| WINNER-OF | فائز م{n} | DRAFT — placeholder in an undecided bracket slot |
| FINAL-MATCH | المباراة النهائية | DRAFT — centre card of the bracket |
| BRACKET-META | اللاعبون: {players} · المباريات: {matches} | DRAFT — needs owner review (bracket header line; wording edited 2026-12-07) |
| ROUND-DAYS | R16: اليوم الأول · QF: اليوم الثاني · SF: اليوم الثاني · Final: اليوم الثالث · الجامعة | DRAFT — from the bracket mock-up; **depends on DEC-01** (final dates/venue) |
| STAFF-SCAN-START | مسح الرمز بالكاميرا | DRAFT — needs owner review (check-in scanner button) · wording edited 2026-12-07 |
| STAFF-SCAN-STOP | إيقاف الكاميرا | DRAFT — needs owner review |
| STAFF-SCAN-HINT | وجّه الكاميرا نحو رمز QR في الدعوة أو بطاقة الدخول | DRAFT — needs owner review · wording edited 2026-12-07 |
| BADGE-TITLE | بطاقة الدخول | DRAFT — needs owner review (entry badge heading; also the manage-page link to it) |
| BADGE-PLAYER | لاعب | DRAFT — needs owner review (badge kind label: player) |
| BADGE-GUEST | ضيف | DRAFT — needs owner review (badge kind label: VIP guest) |
| BADGE-PRINT | اطبع البطاقة | DRAFT — needs owner review (print button on the badge page) |
| BADGE-HINT | أبرز رمز QR عند بوابة الدخول | DRAFT — needs owner review (line under the badge QR) |
| BADGE-VISITOR | زائر | DRAFT — needs owner review (attendance badges 2026-12-09: badge kind label, self-registered visitor) |
| BADGE-BOOTH | عارض | Approved by the owner 2026-12-14: «عارض», not «مشارك بوث» (attendance badges: badge kind label, booth exhibitor) |
| ATTEND-TITLE | تسجيل حضور الفعالية | DRAFT — needs owner review (attendance badges: /attend/ page and nav title) |
| ATTEND-INTRO | سجّل كزائر أو عارض واحصل على بطاقة دخول برمز QR تُبرزها عند البوابة. | DRAFT — needs owner review (/attend/ intro line) |
| ATTEND-KIND-LABEL | نوع التسجيل | DRAFT — needs owner review (/attend/ kind radio label) |
| ATTEND-KIND-VISITOR | زائر | DRAFT — needs owner review (/attend/ kind choice) |
| ATTEND-KIND-BOOTH | عارض (بوث) | DRAFT — needs owner review (/attend/ kind choice) |
| ATTEND-FIELD-ORG | اسم الجهة أو البوث | DRAFT — needs owner review (/attend/ org field, required for booth exhibitors) |
| ATTEND-FIELD-EMAIL | البريد الإلكتروني (نرسل إليه رابط بطاقة الدخول) | DRAFT — needs owner review (/attend/ email field, required) |
| ATTEND-ERR-ORG | أدخل اسم الجهة أو البوث | DRAFT — needs owner review (/attend/ error: booth chosen without an org name) |
| ATTEND-OK | تم تسجيلك! | DRAFT — needs owner review (/attend/ success heading) |
| ATTEND-SAVE-LINK | هذا رابط بطاقة الدخول الخاصة بك — احفظه واطبع البطاقة أو أبرزها من جوالك عند البوابة: | DRAFT — needs owner review (/attend/ success: the badge link line) |
| ATTEND-EMAILED | أرسلنا رابط البطاقة إلى بريدك الإلكتروني أيضًا. | DRAFT — needs owner review (/attend/ success: email note) |
| ATTEND-DUP | هذا الرقم مسجّل من قبل. إن كان لدينا بريد إلكتروني لهذا التسجيل فقد أعدنا إرسال رابط البطاقة إليه، وإن لم يصلك فتواصل مع المنظمين. | DRAFT — needs owner review (/attend/: same phone registers again. One neutral message whether or not an email was re-sent, so the page does not reveal whether the stored row has an address; the link itself is NOT re-shown on screen — review 2026-12-13) |
| ATTEND-EMAIL-LIMIT | سُجّل عدد كبير من البطاقات بهذا البريد الإلكتروني. للتسجيل بعدد أكبر يُرجى التواصل مع المنظمين. | DRAFT — needs owner review (/attend/: one email address already holds ATTEND_PER_EMAIL active badges — review 2026-12-13) |
| ATTEND-WHATSAPP | أرسل الرابط عبر واتساب | DRAFT — needs owner review (/attend/ success: WhatsApp self-share button — the phone channel until an SMS provider is decided, DEC-18) |
| ATTEND-CLOSED | تسجيل الحضور مغلق حاليًا | DRAFT — needs owner review (/attend/ outside registration/event phases) |
| EMAIL-ATTEND-SUBJECT | بطاقة الدخول — {site_name} | DRAFT — needs owner review (attendance confirmation email subject) |
| EMAIL-ATTEND-BODY | أهلًا {name}، تم تسجيلك ({kind}) في الفعالية. هذا رابط بطاقة الدخول الخاصة بك، اطبعها أو أبرزها من جوالك عند البوابة: {badge_url} | DRAFT — needs owner review (attendance confirmation email body) |
| INVITE-KIND | vip: ضيف · visitor: زائر · booth: عارض | DRAFT — needs owner review (door-staff kind label on the check-in card and search list) |
| STAFF-SCAN-ERROR | تعذّر تشغيل الكاميرا — استخدم إدخال الرمز أو البحث بالاسم | DRAFT — needs owner review (camera denied/unavailable) |
| STAFF-OR | أو | DRAFT — divider between scanner and manual entry |
| INVITE-STATUS | created: لم تُرسل · sent: مرسلة · checked_in: تم الحضور · revoked: ملغاة | DRAFT — needs owner review (door-staff status chips) · wording edited 2026-12-07 |
| PRINT-HINT | اطبع هذه الصفحة من المتصفح (Ctrl+P أو ⌘P) على ورق A4. | DRAFT — needs owner review (print kit 2026-12-07: on-screen hint on the player/guest list pages; not printed) |
| PRINT-HINT-BRACKET | اطبع هذه الصفحة من المتصفح (Ctrl+P أو ⌘P) على ورق A4 بالعرض. كل بطولة في صفحة. | DRAFT — needs owner review (print kit: on-screen hint on the bracket sheets page; not printed) |
| PRINT-AS-OF | تاريخ الطباعة: {time} | DRAFT — needs owner review (print kit: printed on every sheet so staff know which copy is newest) |
| PRINT-NO-DRAW | لم تُجرَ القرعة لهذه البطولة بعد | DRAFT — needs owner review (print kit: bracket sheet of a game without a draw) |
| PRINT-PLAYERS-TITLE | قائمة اللاعبين المؤكدين | DRAFT — needs owner review (print kit: player list heading, one per game) |
| PRINT-VIPS-TITLE | قائمة الضيوف | DRAFT — needs owner review (print kit: VIP guest list heading) |
| PRINT-CONTROLLED | نسخة مضبوطة فيها بيانات شخصية — لا تُصوَّر، وتُعاد إلى المنظمين بعد الفعالية. | DRAFT — needs owner review (print kit: line on the player and guest lists; docs/operations.md "controlled copies, collected after") |
| PRINT-GAMERTAG | اسم اللاعب (Gamer Tag) | DRAFT — needs owner review (print kit column header and registration-form label when the game has no player-ID label; wording from JOIN-TEXT) |
| PRINT-GUEST-NAME | اسم الضيف | DRAFT — needs owner review (print kit: guest list column) |
| PRINT-ORG | الجهة | DRAFT — needs owner review (print kit: guest list column; same word as STAFF-SEARCH-HINT) |
| Seed game names | روكيت ليج · فيفا · كول أوف ديوتي · تيكن · فالورانت | candidate games (data; editable in admin). OUTDATED: this lists only the first five; `seed_demo.py` now seeds 14 games, the GAME-* rows above (without GAME-PUBGM). Arabic not changed here |
| GAMES-PENDING-VOTE | تُعتمد قائمة الألعاب بعد انتهاء التصويت العام. | note under the tournaments grid · DRAFT — needs owner review (wording edited 2026-12-07) |
| COUNTDOWN-LABEL | تنطلق الفعالية بعد | hero countdown (design rev 2) · DRAFT — needs owner review (wording edited 2026-12-07) |
| COUNTDOWN-TBA | يُعلن التاريخ قريبًا | hero countdown, until DEC-01 |
| COUNTDOWN-UNITS | يوم · ساعة · دقيقة · ثانية | countdown cells |
| STAT-CAPTIONS | بطولات رئيسية · لاعبًا متنافسًا · مناطق تجربة · أيام متواصلة | big-stats band (3 / 48 / 6 / 3) |
| PATH-PLAYERS | للاعبين — نافس في البطولات | dual-path section title (body reuses JOIN-TEXT) |
| PATH-FANS | للجمهور — عِش الأجواء | dual-path section title (body reuses the KEEP FAQ spectator answer) · DRAFT — needs owner review (wording edited 2026-12-07) |
| TIER-DIAMOND / GOLD / SILVER | الراعي الماسي · الراعي الذهبي · الراعي الفضي · شريك مشارك | tiered sponsor rows (tiers are FACT from the brief) |
| LIVE-NOW | مباشر الآن | live match bar (event days only) |
| LIVE-WATCH | تابع البث | live match bar stream link |

## Privacy notice (`/privacy/`) — DEC-08

All rows DRAFT — needs owner review (and ideally a legal check). Text in [square brackets] is a
placeholder that must be filled before registration opens (G2): controller (Your Vision vs.
university), contact email, hosting confirmation (DEC-05/06), retention period (DEC-08),
under-18 policy (DEC-09), last-updated date. Facts stated match the implementation:
voter cookie 14 days (voting/views.py), HMAC-only IP/UA (docs/voting.md), one vote per phone
and per email, unverified, vote identity superuser-only and wiped by purge_pii (A2), gamer
tags only in public brackets, no national ID, no payments.

| Key | Text | Status |
|---|---|---|
| PRIVACY-TITLE | سياسة الخصوصية | DRAFT — needs owner review |
| PRIVACY-INTRO | توضّح هذه السياسة البيانات التي نجمعها عبر هذا الموقع، وسبب جمعها، ومدة الاحتفاظ بها، وحقوقك المتعلقة بها، وفق نظام حماية البيانات الشخصية في المملكة العربية السعودية. | DRAFT — needs owner review |
| PRIVACY-UPDATED | آخر تحديث: [التاريخ] | DRAFT — date filled at publication |
| PRIVACY-S1-TITLE | الجهة المسؤولة عن البيانات | DRAFT — needs owner review |
| PRIVACY-S1-P1 | [يُحدَّد: Your Vision KSA أو الجامعة العربية المفتوحة] هي الجهة المسؤولة عن البيانات التي تُجمع عبر هذا الموقع. للتواصل في أي شأن يخص بياناتك: [البريد الإلكتروني للتواصل]. | DRAFT — needs owner review |
| PRIVACY-S2-TITLE | البيانات التي نجمعها | DRAFT — needs owner review |
| PRIVACY-S2-P1 | عند التسجيل في البطولات: الاسم الكامل، ورقم الجوال، ومعرّف اللاعب في اللعبة، والبريد الإلكتروني إن أدخلته (اختياري). | DRAFT — needs owner review |
| PRIVACY-S2-P2 | عند إرسال نموذج التسجيل: نحتفظ ببصمة مشفّرة بمفتاح سرّي لعنوان الشبكة ونوع المتصفح ورقم الجوال، للحدّ من التسجيل الآلي والمتكرر، ونحذفها مع بقية بيانات التسجيل. | DRAFT — needs owner review (added 2026-11-13: the registration form now keeps HMAC hashes of IP, user agent and phone for its rate limit — registration/abuse.py; deleted by purge_pii. Reworded 2026-11-13 after review: no longer says the fingerprint "cannot be reversed" — it is a keyed hash, and whoever holds the key (`SIGNALS_SALT`) could test guesses against it, a phone number especially; that only stops being possible once the key is deleted at end of life. PRIVACY-S2-P3 makes the same claim for the vote and needs the same owner decision.) |
| PRIVACY-S2-P3 | عند التصويت: نطلب منك الاسم الكامل، ورقم الجوال، والبريد الإلكتروني، ونسألك هل لديك فريق، فإن كان لديك فريق نسألك عن عدد أعضائه. وكل ذلك إلزامي لإرسال الصوت. ونحفظ هذه البيانات مع اللعبة التي تختارها، فيكون صوتك مرتبطًا بك. وللحدّ من التصويت الآلي والمتكرر نحتفظ أيضًا ببصمة مشفّرة بمفتاح سرّي لعنوان الشبكة ونوع المتصفح، وببصمة لملف تعريف الارتباط الخاص بالتصويت، وبرقم شبكة مقدّم خدمة الإنترنت، ولا نحفظ عنوان الشبكة نفسه. | DRAFT — needs owner review (A2, 2026-12-20, privacy-compliance content, arabic-editor wording: rewritten for the identified vote — was «لا نطلب منك أي بيانات شخصية». Fields from voting/forms.py; the cookie hash is plain SHA-256 (core/security.py token_hash), hence «بصمة» without «بمفتاح سرّي» for it; ASN named as «رقم شبكة مقدّم خدمة الإنترنت») |
| PRIVACY-S2-P4 | لضيوف الدعوات الخاصة: الاسم والجهة ووسيلة التواصل التي تزوّدنا بها الجهة المنظِّمة. | DRAFT — needs owner review |
| PRIVACY-S2-P5 | لا نطلب رقم الهوية الوطنية أو الإقامة، ولا نجمع أي بيانات دفع. | DRAFT — needs owner review |
| PRIVACY-S2-P6 | عند تسجيل الحضور زائرًا أو عارضًا: الاسم الكامل، ورقم الجوال، والبريد الإلكتروني، واسم الجهة أو البوث (إلزامي للعارض واختياري للزائر). ونحفظ وقت موافقتك على هذه السياسة. | DRAFT — needs owner review (added 2026-12-15, privacy review finding 2: the notice did not describe /attend/; Arabic-editor checked, wording adopted from the editor) · S2-P4 (VIP guests, details provided by the organiser) stays accurate for staff-created VIP rows and is NOT replaced |
| PRIVACY-S2-P7 | عند إرسال نموذج تسجيل الحضور: نستخدم بصمة مشفّرة بمفتاح سرّي لعنوان الشبكة ولرقم الجوال في عدّادات مؤقتة تحدّ من التسجيل الآلي والمتكرر. تبقى هذه العدّادات في ذاكرة الخادم فقط، ولا تُحفظ في قاعدة البيانات. | DRAFT — needs owner review (added 2026-12-15, privacy review finding 2: the notice did not describe /attend/; Arabic-editor checked, wording adopted from the editor) |
| PRIVACY-S3-TITLE | لماذا نجمعها | DRAFT — needs owner review |
| PRIVACY-S3-P1 | لتنظيم البطولات وإدارة المقاعد وقائمة الانتظار، والتواصل معك بشأن مشاركتك، وتنظيم دخول الضيوف، وحماية التسجيل والتصويت من التلاعب. | DRAFT — needs owner review · wording edited 2026-12-07 |
| PRIVACY-S3-P2 | لا نستخدم بياناتك في التسويق، ولا نبيعها لأي جهة. | DRAFT — needs owner review |
| PRIVACY-S3-P3 | عند تسجيل الحضور: نستخدم رقم الجوال لمنع تكرار التسجيل، وللتحقق من هويتك عند طلب تصحيح بياناتك أو حذفها، ونرسل رابط بطاقة الدخول إلى بريدك الإلكتروني. | DRAFT — needs owner review (added 2026-12-15, privacy review finding 2: the notice did not describe /attend/; Arabic-editor checked, wording adopted from the editor) · «بالرقم نفسه» was dropped from the editor's text: the database allows one active badge per phone PER KIND |
| PRIVACY-S3-P4 | عند التصويت: نستخدم رقم الجوال والبريد الإلكتروني للتأكد من أن كل شخص يصوّت مرة واحدة، فلا نقبل إلا صوتًا واحدًا لكل رقم جوال وصوتًا واحدًا لكل بريد إلكتروني. ولا نتحقق منهما برمز أو رابط، لذلك تبقى نتيجة التصويت استرشادية. ولا نرسل إليك شيئًا، ولا نتواصل معك عبرهما. ويطّلع مديرو الموقع على اسمك مع رقم جوالك وبريدك الإلكتروني في قائمة الأصوات بلوحة الإدارة، وهي القائمة التي تُراجَع فيها الأصوات المشبوهة. ونستخدم إجابتك عن سؤال الفريق في التخطيط للبطولات. | DRAFT — needs owner review (A2, 2026-12-20, privacy-compliance content, arabic-editor wording: purpose of the vote identity. One vote per phone and per email = the partial unique constraints in voting/models.py; nothing is sent to voters. The name has no coded purpose beyond the admin list: owner question under DEC-03. «التخطيط للبطولات» for the team answer is the stated design intent (docs/voting.md), owner to confirm) |
| PRIVACY-S4-TITLE | ما يظهر للعامة | DRAFT — needs owner review |
| PRIVACY-S4-P1 | تعرض جداول المباريات ونتائجها معرّف اللاعب في اللعبة (Gamer Tag) فقط، ولا يظهر اسمك الكامل أو رقم جوالك. | DRAFT — needs owner review · wording edited 2026-12-07 |
| PRIVACY-S4-P2 | لا تظهر بطاقة الدخول إلا لمن لديه رابطها، ويظهر عليها اسمك واسم الجهة أو البوث إن وُجد. | DRAFT — needs owner review (added 2026-12-15, privacy review finding 2: the notice did not describe /attend/; Arabic-editor checked, wording adopted from the editor) |
| PRIVACY-S5-TITLE | ملفات تعريف الارتباط (الكوكيز) | DRAFT — needs owner review |
| PRIVACY-S5-P1 | تستخدم نماذج التصويت والتسجيل ملف تعريف ارتباط أمنيًا لحمايتها من الطلبات المزوّرة. وتستخدم صفحة التصويت ملفًا ثانيًا لمنع تكرار التصويت من المتصفح نفسه، وتنتهي صلاحيته بعد 14 يومًا. ويستخدم نموذجا التصويت والتسجيل أداة Cloudflare Turnstile للتحقق من أن المستخدم ليس برنامجًا آليًا. | DRAFT — needs owner review · wording edited 2026-12-07 |
| PRIVACY-S5-P2 | لا نستخدم ملفات تتبّع أو أدوات إعلانية. | DRAFT — needs owner review |
| PRIVACY-S5-P3 | يستخدم نموذج تسجيل الحضور أيضًا ملف تعريف الارتباط الأمني وأداة Cloudflare Turnstile. | DRAFT — needs owner review (added 2026-12-15, privacy review finding 2: the notice did not describe /attend/; Arabic-editor checked, wording adopted from the editor) |
| PRIVACY-S6-TITLE | أين تُحفظ البيانات ومن يطّلع عليها | DRAFT — needs owner review |
| PRIVACY-S6-P1 | تُحفظ البيانات على خوادم داخل المملكة العربية السعودية [يُؤكَّد بعد اعتماد الاستضافة]، ويمر الاتصال بالموقع عبر خدمة Cloudflare لحمايته وتسريعه. | DRAFT — needs owner review |
| PRIVACY-S6-P2 | يطّلع على بيانات التسجيل فريق التنظيم المخوَّل فقط، وقد نشارك قوائم المشاركين والنتائج مع الاتحاد السعودي للرياضات الإلكترونية لأغراض تنظيم الفعالية دون غيرها. | DRAFT — needs owner review |
| PRIVACY-S6-P3 | لا يطّلع على الاسم الكامل ورقم الجوال والبريد الإلكتروني التي تُدخَل عند التصويت إلا مديرو الموقع، أما من يحق له الاطلاع على الأصوات من بقية فريق التنظيم فيراها دون هذه البيانات. ولا نشارك هذه البيانات مع الاتحاد السعودي للرياضات الإلكترونية ولا مع أي جهة أخرى. | DRAFT — needs owner review (A2, 2026-12-20, privacy-compliance content, arabic-editor wording: true by code — voter name/phone/email are not in BallotAdmin.supervisor_fields, and there is no ballot export. The no-sharing promise to the Federation is an owner commitment: confirm) |
| PRIVACY-S7-TITLE | مدة الاحتفاظ بالبيانات | DRAFT — needs owner review |
| PRIVACY-S7-P1 | نحذف بيانات اللاعبين والضيوف خلال [30–90] يومًا من انتهاء الفعالية. | DRAFT — needs owner review |
| PRIVACY-S7-P2 | تبقى البصمات المحفوظة مع كل صوت إلى أن نحذف المفتاح السرّي مع بقية بيانات المشاركين، ولا يمكن بعد ذلك ربطها بأي شخص. ويبقى رقم شبكة مقدّم خدمة الإنترنت مع الصوت بعد ذلك، وهو يدل على شبكة مقدّم الخدمة لا على الشخص. | DRAFT — needs owner review (A2, 2026-12-20, privacy-compliance content, arabic-editor wording: the old 14-day sentence dropped — strip_vote_signals only nulls a JSON holding a copy of held_reason, which stays as a column, so «نحذف البيانات المؤقتة» misled next to identity data. ASN is never deleted, said plainly) |
| PRIVACY-S7-P3 | نحذف بيانات الزوار والعارضين الذين سجّلوا حضورهم في موعد حذف بيانات اللاعبين نفسه. | DRAFT — needs owner review (added 2026-12-15, privacy review finding 2: the notice did not describe /attend/; Arabic-editor checked, wording adopted from the editor) · wording is the editor's, written without a [placeholder] on purpose (no new gap for the owner); S7-P1 still says «اللاعبين والضيوف» — owner may want «الضيوف» to name visitors and exhibitors |
| PRIVACY-S7-P4 | نحذف الاسم الكامل ورقم الجوال والبريد الإلكتروني التي تُدخَل عند التصويت في موعد حذف بيانات اللاعبين نفسه، ويبقى الصوت بعد ذلك في النتائج دونها. | DRAFT — needs owner review (A2, 2026-12-20, privacy-compliance content, arabic-editor wording: today's truth — purge_pii blanks voter_name/phone/email at the end-of-life deadline. If the owner accepts A4 (blank them 14 days after the vote closes), rewrite this row with that date) |
| PRIVACY-S8-TITLE | حقوقك | DRAFT — needs owner review |
| PRIVACY-S8-P1 | يحق لك الاطلاع على بياناتك، وطلب تصحيحها أو حذفها، وسحب موافقتك في أي وقت. | DRAFT — needs owner review |
| PRIVACY-S8-P2 | يمكنك الانسحاب من البطولة عبر رابط الإدارة الخاص بك، ولأي طلب آخر راسلنا على [البريد الإلكتروني للتواصل]. | DRAFT — needs owner review |
| PRIVACY-S8-P3 | عند تنفيذ طلب الحذف نُزيل اسمك ورقم جوالك وبريدك الإلكتروني واسم الجهة أو البوث إن وُجد، وإن كنت ضمن جدول مباريات نستبدل معرّفك في اللعبة باسم محايد. | DRAFT — needs owner review (added 2026-12-15, privacy review finding 2: the notice did not describe /attend/; Arabic-editor checked, wording adopted from the editor) |
| PRIVACY-S8-P4 | إن كنت قد شاركت في التصويت، فعند تنفيذ طلب الحذف نُزيل اسمك ورقم جوالك وبريدك الإلكتروني من صوتك، وتبقى اللعبة التي اخترتها وإجابتك عن سؤال الفريق في النتائج دونها. ويمكنك أيضًا أن تطلب إزالة بياناتك إن أدخلها شخص آخر في التصويت، بمراسلتنا على البريد الإلكتروني للتواصل المذكور أعلاه. | DRAFT — needs owner review (A2, 2026-12-20, privacy-compliance content, arabic-editor wording: describes erase_person AFTER task A3 (ballots covered: identity blanked, status, choices and team answer kept). NOT true until A3 merges — do not ship this row before it) |
| PRIVACY-S9-TITLE | المشاركون دون 18 عامًا | DRAFT — needs owner review |
| PRIVACY-S9-P1 | [يُحدَّد بعد اعتماد سياسة مشاركة من هم دون 18 عامًا وموافقة ولي الأمر.] | DRAFT — needs owner review |
| PRIVACY-S10-TITLE | تحديث هذه السياسة | DRAFT — needs owner review |
| PRIVACY-S10-P1 | قد نحدّث هذه السياسة عند الحاجة، ويظهر تاريخ آخر تحديث أعلى هذه الصفحة. | DRAFT — needs owner review |

## System / errors (all DRAFT)

| Key | Text |
|---|---|
| ERR-RETRY | حدث خطأ مؤقت — يُرجى المحاولة مرة أخرى |
| ERR-500-TITLE | خطأ | DRAFT — needs owner review (was in code, not in doc). Literal in templates/core/500.html (`<title>`); the 500 page cannot rely on the content context, so it stays a literal there. Its body text is ERR-RETRY. |
| ERR-404 | الصفحة غير موجودة |
| ERR-CSRF | انتهت صلاحية الصفحة. أعد تحميلها ثم حاول مرة أخرى. | DRAFT — needs owner review (rehearsal 2026-12-07) |
| ERR-RELOAD | إعادة تحميل الصفحة | DRAFT — needs owner review (rehearsal 2026-12-07) |
| ERR-403 | ليست لديك صلاحية لفتح هذه الصفحة | DRAFT — needs owner review (rehearsal 2026-12-07) |
| ERR-BACK-STAFF | العودة إلى لوحة الإدارة | DRAFT — needs owner review (rehearsal 2026-12-07) |
| ERR-PHONE-INVALID | أدخل رقم جوال سعودي صحيحًا، مثل 0512345678 | DRAFT — needs owner review (rehearsal 2026-12-07) |
| PHASE-SOON | قريبًا — تابعونا |

## Replies to data-erasure requests (staff emails, not shown on the site — all DRAFT)

Used by hand from the organiser's mailbox (docs/operations.md → Erasing one person). Not in core/content.py.

| Key | Text | Status |
|---|---|---|
| ERASE-REPLY-VERIFY | السلام عليكم، وصلنا طلبك بحذف بياناتك. قبل التنفيذ نحتاج إلى التأكد من هويتك: يُرجى الرد من البريد الإلكتروني الذي سجّلت به، أو إرسال رقم الجوال المسجَّل مع لقطة شاشة من رابط الإدارة الخاص بك أو من بطاقة الدخول. لن نُجري أي تغيير قبل ذلك. | DRAFT — needs owner review (added 2026-12-15, Arabic-editor checked). A screenshot only proves the sender has the link — privacy-compliance to decide whether that is enough |
| ERASE-REPLY-DONE | السلام عليكم، نفّذنا طلبك: حذفنا اسمك ورقم جوالك وبريدك الإلكتروني واسم الجهة أو البوث إن وُجد، ولم يعد رابط الإدارة ولا رابط بطاقة الدخول السابقان يعملان. قد تبقى نسخة من بياناتك في النسخ الاحتياطية للنظام حتى تنتهي مدة حفظها. | DRAFT — needs owner review (added 2026-12-15, Arabic-editor checked) |
| ERASE-REPLY-DONE-BRACKET | واستبدلنا معرّفك في اللعبة باسم محايد في جدول المباريات، ويبقى قرار مقعدك في البطولة للحكّام. | DRAFT — needs owner review (added 2026-12-15). Add to ERASE-REPLY-DONE only when the command report says the person is in a drawn bracket. Editor wrote «لحَكَم البطولة»; changed to «للحكّام», the term the site already uses (Prizes row) — not re-checked by the editor |

## Still TODO (owner)

Event date + venue text · 3-day schedule · prize values · privacy notice (DEC-08) · guardian
consent text if minors allowed (DEC-09) · sponsor names/logos · stream link labels ·
new hero paragraph (HERO-TEXT replacement) · final game display names after the vote ·
review of «طوال اليوم» and «أفضل لاعب في اليوم» wording for a 3-day event.
