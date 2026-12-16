"""
Arabic user-facing strings — mirrors docs/content-ar.md (the single source of truth).

RULES (CLAUDE.md hard rule 1):
- Copy strings from docs/content-ar.md EXACTLY. Never invent or "fix" Arabic here.
- KEEP = verbatim from reference/prototype.html. DRAFT = pending owner review.
- When the owner approves/changes a string, update docs/content-ar.md FIRST, then here.

Templates access these via the `content` context variable (core.context.site_context),
e.g. {{ content.HERO_TITLE }}. Keys use underscores (template-safe) but map 1:1 to
the dash keys in docs/content-ar.md.
"""

CONTENT = {
    # Site name, brand, footer -------------------------------------- KEEP
    "SITE_NAME": "يوم الرياضات الإلكترونية",
    "FOOTER_1": "يوم الرياضات الإلكترونية · الرياض",
    "FOOTER_2": "الرعاة والشركاء: تضاف الشعارات هنا",
    # Logo lockup — wording copied from the owner-supplied event logo (2026-10-21). DRAFT
    "LOGO_TITLE": "تجمع الرياضات الإلكترونية",
    "LOGO_SUB": "الجامعة العربية المفتوحة",
    # Navigation ------------------------------------------------------ KEEP
    "NAV_GAMES": "البطولات",
    "NAV_ZONES": "المناطق",
    "NAV_SCHEDULE": "الجدول",
    "NAV_PRIZES": "الجوائز",
    "NAV_FAQ": "الأسئلة",
    "NAV_REGISTER": "التسجيل",
    "NAV_VOTE": "التصويت",  # DRAFT
    # Hero -------------------------------------------------------------
    "HERO_TITLE": "يوم الرياضات الإلكترونية",  # KEEP
    # DRAFT (HERO-TEXT replacement; old prototype text was 1-day/teams)
    "HERO_TEXT": (
        "ثلاثة أيام من المنافسات الفردية في ثلاث بطولات، مع منطقة للعب الحر وتجارب واقع "
        "افتراضي. نافس على المسرح الرئيسي أمام الجمهور."
    ),
    "HERO_BTN_REGISTER": "سجّل الآن",  # KEEP
    "HERO_BTN_VOTE": "صوّت الآن",  # DRAFT
    "HERO_BTN_SCHEDULE": "جدول الفعالية",  # DRAFT (replaces one-day "جدول اليوم")
    "HERO_STAT_1_NUM": "3",  # DRAFT
    "HERO_STAT_1_LABEL": "بطولات",  # DRAFT
    "HERO_STAT_2_NUM": "6",  # KEEP
    "HERO_STAT_2_LABEL": "مناطق تجربة",  # KEEP
    "HERO_STAT_3_NUM": "3",  # DRAFT
    "HERO_STAT_3_LABEL": "أيام",  # DRAFT
    # Section headings -------------------------------------------------
    "SEC_GAMES": "البطولات",  # KEEP
    # DRAFT (prototype said "أربع")
    "SEC_GAMES_LEAD": "ثلاث بطولات بنظام خروج المغلوب، والنهائيات كلها على المسرح الرئيسي.",
    "SEC_ZONES": "مناطق الفعالية",  # KEEP
    "SEC_SCHEDULE": "جدول الفعالية",  # DRAFT (replaces "جدول اليوم")
    "SEC_PRIZES": "الجوائز",  # KEEP
    "SEC_RULES": "قواعد المشاركة",  # KEEP
    "SEC_FAQ": "أسئلة متكررة",  # KEEP
    "SEC_JOIN": "احجز مقعدك في البطولة",  # KEEP
    "JOIN_TEXT": "المقاعد محدودة لكل بطولة. جهّز اسمك، اسم اللاعب (Gamer Tag)، والبطولة التي تريدها.",  # KEEP
    # Zones (all KEEP — exact prototype text) ---------------------------
    "ZONES": [
        ("المسرح الرئيسي", "شاشة عرض كبيرة، معلّق مباشر، ومدرجات للجمهور."),
        ("ساحة البطولات", "محطات لعب مجهزة للأدوار التمهيدية مع حكّام."),
        ("اللعب الحر", "أجهزة مفتوحة للجميع طوال اليوم بدون تسجيل."),
        ("الواقع الافتراضي", "تجارب VR قصيرة بالدور، مع مشرف لكل محطة."),
        ("ركن الريترو", "ألعاب كلاسيكية وأجهزة أركيد لمن يحب القديم."),
        ("معرض المجسمات", "مجسمات مطبوعة بتقنية ثلاثية الأبعاد وركن للتصوير."),
    ],
    # Schedule ----------------------------------------------------------
    "SCHEDULE_NOTE": "الجدول مقترح، والتاريخ والمكان يُعلنان عند اعتمادهما.",  # KEEP
    "SCHEDULE_TBA": "يُعلن جدول الأيام الثلاثة قريبًا.",  # DRAFT (3-day schedule TODO)
    # Prizes (KEEP — exact prototype text) -------------------------------
    "PRIZES": [
        ("1", "المركز الأول", "كأس البطولة، ميدالية ذهبية، والجائزة الكبرى."),
        ("2", "المركز الثاني", "ميدالية فضية وجائزة قيّمة."),
        ("3", "المركز الثالث", "ميدالية برونزية وجائزة."),
        ("★", "أفضل لاعب في اليوم", "يختاره الحكّام من كل البطولات."),
    ],
    # Rules (first five KEEP; last one DRAFT — one-tournament rule) -------
    "RULES": [
        "الحضور قبل موعد مباراتك بربع ساعة، والتأخر يعني خسارة المباراة.",
        "قرار الحكم نهائي في كل الخلافات.",
        "يُسمح بإحضار يد التحكم أو السماعة الخاصة بك.",
        "الروح الرياضية شرط، وأي إساءة تعني الاستبعاد.",
        "يمنع استخدام أي برامج أو أدوات غش.",
        "يمكن لكل لاعب التسجيل في بطولة واحدة فقط لإتاحة الفرصة لأكبر عدد من اللاعبين.",
    ],
    # FAQ (KEEP; team-tournament Q removed — all tournaments are 1v1) -----
    "FAQ": [
        (
            "هل أقدر أحضر كمتفرج فقط؟",
            "نعم. منطقة اللعب الحر والواقع الافتراضي وركن الريترو مفتوحة للجميع، والمدرجات متاحة لمتابعة النهائيات.",
        ),
        (
            "هل الأجهزة متوفرة؟",
            "كل الأجهزة والشاشات متوفرة في الموقع. أحضر ملحقاتك الخاصة فقط لو تفضّلها.",
        ),
        ("متى يغلق التسجيل؟", "يغلق عند اكتمال المقاعد في كل بطولة، فالأولوية للأسبق."),
    ],
    # Card labels (KEEP)
    "LABEL_SEATS": "المقاعد",
    "LABEL_PLATFORM": "المنصة",
    "SEATS_LEFT": "المقاعد المتبقية: {n}",  # DRAFT
    # Vote flow (all DRAFT — DEC-03) --------------------------------------
    "VOTE_TITLE": "صوّت لاختيار ألعاب البطولات",
    "VOTE_INSTR": "اختر لعبة واحدة من القائمة. صوت واحد لكل شخص.",
    "VOTE_FIELD_EMAIL": "البريد الإلكتروني",
    # Team question (2026-12-16, all DRAFT): asked on every ballot;
    # «نعم» requires the team size (2–5, covering the common esports team modes).
    "VOTE_TEAM_Q": "هل لديك فريق؟",
    "VOTE_TEAM_YES": "نعم، لدي فريق",
    "VOTE_TEAM_NO": "لا",
    "VOTE_TEAM_SIZE": "عدد أعضاء الفريق",
    "VOTE_SUBMIT": "إرسال الصوت",
    "VOTE_DONE": "تم تسجيل صوتك، شكرًا لمشاركتك.",
    "VOTE_DUP": "لقد شاركت في التصويت مسبقًا.",
    "VOTE_CLOSED": "انتهى التصويت. تابعنا لمعرفة الألعاب المختارة.",
    "VOTE_RULES": (
        "قواعد الاحتساب: صوت واحد لكل شخص. تُرصد الأصوات المشبوهة آليًا وتُراجع، وقد "
        "تُستبعد الأصوات المكررة أو الصادرة عن برامج آلية. نتيجة التصويت استرشادية وتساعد "
        "المنظمين في اختيار الألعاب، وقرار المنظمين نهائي."
    ),
    "VOTE_RESULTS_TITLE": "نتائج التصويت",
    "VOTE_RESULTS_NOTE": "الأصوات المحتسبة: {counted} · الأصوات قيد المراجعة أو المستبعدة: {held}",
    # Registration flow (all DRAFT) ---------------------------------------
    "REG_TITLE": "التسجيل في البطولة",
    "REG_CHOOSE": "اختر بطولتك — يمكنك التسجيل في بطولة واحدة فقط",
    "REG_FIELD_NAME": "الاسم الكامل",
    "REG_FIELD_PHONE": "رقم الجوال",
    "REG_FIELD_EMAIL": "البريد الإلكتروني (اختياري — نرسل إليه رابط إدارة التسجيل)",
    "REG_CONSENT": "أوافق على سياسة الخصوصية ومعالجة بياناتي لأغراض تنظيم الفعالية",
    "REG_SUBMIT": "تأكيد التسجيل",
    "REG_OK_CONFIRMED": "تم تأكيد تسجيلك في {game}",
    "REG_OK_WAITLIST": "اكتملت المقاعد — تمت إضافتك إلى قائمة الانتظار (ترتيبك: {n})",
    "REG_SAVE_LINK": "احفظ هذا الرابط لإدارة تسجيلك:",
    "REG_LINK_EMAILED": "أرسلنا رابط إدارة التسجيل إلى بريدك الإلكتروني أيضًا.",
    "REG_DUP_TOURNAMENT": "لديك تسجيل قائم بالفعل — يمكن لكل لاعب التسجيل في بطولة واحدة فقط",
    "REG_LINK_EXISTING": "استخدم رابط الإدارة الذي حصلت عليه سابقًا، أو تواصل مع المنظمين إذا فقدته.",
    "REG_FULL": "اكتملت المقاعد وقائمة الانتظار لهذه البطولة",
    # DRAFT — needs owner review (audit 2026-11-13: app-side registration rate limit)
    "REG_RATE_LIMITED": "وصلنا عدد كبير من محاولات التسجيل من هذا الجهاز أو هذه الشبكة — يُرجى المحاولة لاحقًا، أو التواصل مع المنظمين.",
    "REG_CLOSED": "التسجيل مغلق حاليًا",
    # Form validation messages (DRAFT — needs owner review; added 2026-12-07 so no English
    # Django default ever shows on the Arabic form; USE_I18N stays off by design)
    "ERR_REQUIRED": "هذا الحقل مطلوب",
    "ERR_EMAIL_INVALID": "أدخل بريدًا إلكترونيًا صحيحًا",
    "ERR_MAX_LENGTH": "الحد الأقصى {max} حرفًا",
    "ERR_INVALID_VALUE": "القيمة المُدخلة غير صالحة",
    "ERR_CONSENT_REQUIRED": "يجب الموافقة على سياسة الخصوصية للمتابعة",
    "REG_WITHDRAW": "الانسحاب من البطولة",
    "REG_WITHDRAW_CONFIRM": "هل تريد الانسحاب من البطولة؟ إن كان لك مقعد مؤكَّد فسينتقل إلى أول لاعب في قائمة الانتظار.",
    "REG_WITHDRAWN": "تم انسحابك. نراك في منطقة اللعب الحر.",
    # Manage-link email (DRAFT)
    "EMAIL_MANAGE_SUBJECT": "رابط إدارة تسجيلك — {site_name}",
    "EMAIL_MANAGE_BODY": (
        "أهلًا {name}، تم استلام تسجيلك في بطولة {game}. حالة التسجيل: {status}. "
        "لإدارة تسجيلك أو الانسحاب، استخدم هذا الرابط الخاص بك ولا تشاركه مع أحد: {manage_url}"
    ),
    # Registration status words used inside the email (DRAFT — needs owner review)
    "EMAIL_STATUS_CONFIRMED": "مؤكد",
    "EMAIL_STATUS_WAITLISTED": "في قائمة الانتظار",
    "EMAIL_STATUS_WITHDRAWN": "منسحب",
    "EMAIL_STATUS_REMOVED": "مستبعد",
    # Bracket (all DRAFT) ---------------------------------------------------
    "BRACKET_TITLE": "جدول المباريات والنتائج",
    "ROUND_NAMES": {1: "دور الـ16", 2: "ربع النهائي", 3: "نصف النهائي", 4: "النهائي"},
    "MATCH_PENDING": "لم تُلعب بعد",
    "MATCH_FORFEIT": "انسحاب",
    "CHAMPION": "البطل",
    "BRACKET_AUTO": "يتحدّث الجدول تلقائيًا",  # DRAFT — live badge on the bracket page
    # Bracket tree (DRAFT — from Yousef's bracket mock-up, 2026-10-22; days pending DEC-01)
    "MATCH_NO": "م{n}",
    "WINNER_OF": "فائز م{n}",
    "FINAL_MATCH": "المباراة النهائية",
    "BRACKET_META": "اللاعبون: {players} · المباريات: {matches}",
    "ROUND_DAYS": {
        1: "اليوم الأول",
        2: "اليوم الثاني",
        3: "اليوم الثاني",
        4: "اليوم الثالث · الجامعة",
    },
    # Invitations / check-in -------------------------------------------------
    "INVITE_TITLE": "دعوة خاصة — تجمع الرياضات الإلكترونية",  # DRAFT
    "INVITE_BODY": "يسعدنا دعوتكم لحضور الفعالية. يُرجى إبراز رمز الدعوة عند البوابة.",  # DRAFT
    "CHECKIN_OK": "تم تأكيد الحضور — أهلًا وسهلًا",  # APPROVED (owner, 2026-10)
    "CHECKIN_ALREADY": "سُجّل الحضور مسبقًا ({time})",  # DRAFT
    "CHECKIN_INVALID": "رمز غير صالح",  # DRAFT
    # Home — design rev 3.1 additions (all DRAFT unless noted) -----------------
    "COUNTDOWN_LABEL": "تنطلق الفعالية بعد",
    "COUNTDOWN_TBA": "يُعلن التاريخ قريبًا",
    "UNIT_DAY": "يوم",
    "UNIT_HOUR": "ساعة",
    "UNIT_MIN": "دقيقة",
    "UNIT_SEC": "ثانية",
    # Moved from home.html literals (2026-12-07); same text, DRAFT — needs owner review
    "HERO_TITLE_LEAD": "يوم",
    "HERO_TITLE_HL": "الرياضات الإلكترونية",
    "CHIP_KNOCKOUT": "خروج المغلوب",
    "TICKER": ["16 لاعبًا لكل بطولة", "النهائيات على المسرح الرئيسي", "الدخول للجمهور مجاني"],
    "STATS_BAND": [
        ("3", "بطولات رئيسية"),
        ("48", "لاعبًا متنافسًا"),
        ("6", "مناطق تجربة"),
        ("3", "أيام متواصلة"),
    ],
    "PATH_PLAYERS": "للاعبين — نافس في البطولات",
    "PATH_FANS": "للجمهور — عِش الأجواء",
    # KEEP (FAQ answer text, reused on the fans card)
    "PATH_FANS_TEXT": "منطقة اللعب الحر والواقع الافتراضي وركن الريترو مفتوحة للجميع، والمدرجات متاحة لمتابعة النهائيات.",
    "GAMES_PENDING_VOTE": "تُعتمد قائمة الألعاب بعد انتهاء التصويت العام.",
    "LIVE_NOW": "مباشر الآن",
    "LIVE_WATCH": "تابع البث",
    "TIER_DIAMOND": "الراعي الماسي",
    "TIER_GOLD": "الراعي الذهبي",
    "TIER_SILVER": "الراعي الفضي · شريك مشارك",
    "DAY_1": "اليوم الأول",
    "DAY_2": "اليوم الثاني",
    "DAY_3": "اليوم الثالث — النهائيات",
    "SCHEDULE_ROW_TBA": "تُعلن الفقرات لاحقًا",
    # Staff pages (all DRAFT) --------------------------------------------------
    "STAFF_RESULTS_TITLE": "إدخال النتائج",
    "STAFF_CHECKIN_TITLE": "تسجيل الحضور",
    "STAFF_SEARCH": "بحث",
    "STAFF_SIGNED_IN": "مسجّل الدخول باسم {user}",
    "STAFF_LOGOUT": "تسجيل الخروج",
    "STAFF_MATCH": "مباراة {n}",
    "STAFF_PICK_WINNER": "اختر الفائز",
    "STAFF_SCORE": "النتيجة (اختياري)",
    "STAFF_SAVE_RESULT": "حفظ النتيجة",
    "STAFF_RESULT_SAVED": "تم حفظ النتيجة — الفائز: {winner}",
    "STAFF_NO_PENDING": "لا توجد مباريات بانتظار نتيجة حاليًا",
    "STAFF_ALL_GAMES": "كل الألعاب",
    "STAFF_ERR_WINNER": "اختر أحد اللاعبَين قبل الحفظ",
    "STAFF_ERR_SAVE": "تعذّر حفظ النتيجة — حدّث الصفحة وحاول مجددًا",
    "STAFF_TOKEN": "رمز الدعوة أو البطاقة أو الرابط",
    "STAFF_LOOKUP": "تحقّق من الرمز",
    "STAFF_VERIFY_ID": "تحقّق من الهوية قبل التأكيد",
    "STAFF_CONFIRM_CHECKIN": "تأكيد الحضور",
    "STAFF_CHECKED_BY": "بواسطة {user}",
    "STAFF_SEARCH_HINT": "ابحث باسم الضيف أو الجهة",
    "STAFF_NO_RESULTS": "لا توجد نتائج مطابقة",
    "STAFF_SELECT": "اختيار",
    "STAFF_NEXT_GUEST": "التالي",
    "STAFF_SCAN_START": "مسح الرمز بالكاميرا",
    "STAFF_SCAN_STOP": "إيقاف الكاميرا",
    "STAFF_SCAN_HINT": "وجّه الكاميرا نحو رمز QR في الدعوة أو بطاقة الدخول",
    "STAFF_SCAN_ERROR": "تعذّر تشغيل الكاميرا — استخدم إدخال الرمز أو البحث بالاسم",
    "STAFF_OR": "أو",
    # Entry badges (players + VIP guests) ------------------------------------- DRAFT
    "BADGE_TITLE": "بطاقة الدخول",
    "BADGE_PLAYER": "لاعب",
    "BADGE_GUEST": "ضيف",
    "BADGE_PRINT": "اطبع البطاقة",
    "BADGE_HINT": "أبرز رمز QR عند بوابة الدخول",
    # Attendance badges — visitors + booth exhibitors (all DRAFT, 2026-12-09) ----
    "BADGE_VISITOR": "زائر",
    "BADGE_BOOTH": "عارض",
    "ATTEND_TITLE": "تسجيل حضور الفعالية",
    "ATTEND_INTRO": "سجّل كزائر أو عارض واحصل على بطاقة دخول برمز QR تُبرزها عند البوابة.",
    "ATTEND_KIND_LABEL": "نوع التسجيل",
    "ATTEND_KIND_VISITOR": "زائر",
    "ATTEND_KIND_BOOTH": "عارض (بوث)",
    "ATTEND_FIELD_ORG": "اسم الجهة أو البوث",
    "ATTEND_FIELD_EMAIL": "البريد الإلكتروني (نرسل إليه رابط بطاقة الدخول)",
    "ATTEND_ERR_ORG": "أدخل اسم الجهة أو البوث",
    "ATTEND_OK": "تم تسجيلك!",
    "ATTEND_SAVE_LINK": (
        "هذا رابط بطاقة الدخول الخاصة بك — احفظه واطبع البطاقة أو أبرزها من جوالك عند البوابة:"
    ),
    "ATTEND_EMAILED": "أرسلنا رابط البطاقة إلى بريدك الإلكتروني أيضًا.",
    "ATTEND_DUP": (
        "هذا الرقم مسجّل من قبل. إن كان لدينا بريد إلكتروني لهذا التسجيل فقد أعدنا إرسال "
        "رابط البطاقة إليه، وإن لم يصلك فتواصل مع المنظمين."
    ),
    "ATTEND_EMAIL_LIMIT": (
        "سُجّل عدد كبير من البطاقات بهذا البريد الإلكتروني. للتسجيل بعدد أكبر يُرجى التواصل مع المنظمين."
    ),
    "ATTEND_WHATSAPP": "أرسل الرابط عبر واتساب",
    "ATTEND_CLOSED": "تسجيل الحضور مغلق حاليًا",
    "EMAIL_ATTEND_SUBJECT": "بطاقة الدخول — {site_name}",
    "EMAIL_ATTEND_BODY": (
        "أهلًا {name}، تم تسجيلك ({kind}) في الفعالية. هذا رابط بطاقة الدخول الخاصة بك، "
        "اطبعها أو أبرزها من جوالك عند البوابة: {badge_url}"
    ),
    # kind labels for door staff + the badge card (model choices stay English for admin)
    "INVITE_KIND": {
        "vip": "ضيف",
        "visitor": "زائر",
        "booth": "عارض",
    },
    # invitation status labels for door staff (model choices are English for admin)
    "INVITE_STATUS": {
        "created": "لم تُرسل",
        "sent": "مرسلة",
        "checked_in": "تم الحضور",
        "revoked": "ملغاة",
    },
    # Staff print kit (bracket sheets, player and guest lists) ---------------- DRAFT
    "PRINT_HINT": "اطبع هذه الصفحة من المتصفح (Ctrl+P أو ⌘P) على ورق A4.",
    "PRINT_HINT_BRACKET": (
        "اطبع هذه الصفحة من المتصفح (Ctrl+P أو ⌘P) على ورق A4 بالعرض. كل بطولة في صفحة."
    ),
    "PRINT_AS_OF": "تاريخ الطباعة: {time}",
    "PRINT_NO_DRAW": "لم تُجرَ القرعة لهذه البطولة بعد",
    "PRINT_PLAYERS_TITLE": "قائمة اللاعبين المؤكدين",
    "PRINT_VIPS_TITLE": "قائمة الضيوف",
    "PRINT_CONTROLLED": (
        "نسخة مضبوطة فيها بيانات شخصية — لا تُصوَّر، وتُعاد إلى المنظمين بعد الفعالية."
    ),
    "PRINT_GAMERTAG": "اسم اللاعب (Gamer Tag)",
    "PRINT_GUEST_NAME": "اسم الضيف",
    "PRINT_ORG": "الجهة",
    # Privacy notice (all DRAFT — DEC-08; [brackets] = owner input needed) --------------
    "PRIVACY_TITLE": "سياسة الخصوصية",
    "PRIVACY_INTRO": "توضّح هذه السياسة البيانات التي نجمعها عبر هذا الموقع، وسبب جمعها، ومدة الاحتفاظ بها، وحقوقك المتعلقة بها، وفق نظام حماية البيانات الشخصية في المملكة العربية السعودية.",
    "PRIVACY_UPDATED": "آخر تحديث: [التاريخ]",
    "PRIVACY_SECTIONS": [
        (
            "الجهة المسؤولة عن البيانات",
            [
                "[يُحدَّد: Your Vision KSA أو الجامعة العربية المفتوحة] هي الجهة المسؤولة عن البيانات التي تُجمع عبر هذا الموقع. للتواصل في أي شأن يخص بياناتك: [البريد الإلكتروني للتواصل].",
            ],
        ),
        (
            "البيانات التي نجمعها",
            [
                "عند التسجيل في البطولات: الاسم الكامل، ورقم الجوال، ومعرّف اللاعب في اللعبة، والبريد الإلكتروني إن أدخلته (اختياري).",
                # DRAFT — added 2026-11-13 (registration rate limit stores hashes only);
                # reworded after review: a keyed hash is not "irreversible" while the key exists
                "عند إرسال نموذج التسجيل: نحتفظ ببصمة مشفّرة بمفتاح سرّي لعنوان الشبكة ونوع المتصفح ورقم الجوال، للحدّ من التسجيل الآلي والمتكرر، ونحذفها مع بقية بيانات التسجيل.",
                "عند التصويت: لا نطلب منك أي بيانات شخصية. نحتفظ ببصمة مشفّرة بمفتاح سرّي لعنوان الشبكة ونوع المتصفح، للحدّ من التصويت المتكرر، ولا نحفظ عنوان الشبكة نفسه.",
                "لضيوف الدعوات الخاصة: الاسم والجهة ووسيلة التواصل التي تزوّدنا بها الجهة المنظِّمة.",
                "لا نطلب رقم الهوية الوطنية أو الإقامة، ولا نجمع أي بيانات دفع.",
            ],
        ),
        (
            "لماذا نجمعها",
            [
                "لتنظيم البطولات وإدارة المقاعد وقائمة الانتظار، والتواصل معك بشأن مشاركتك، وتنظيم دخول الضيوف، وحماية التسجيل والتصويت من التلاعب.",
                "لا نستخدم بياناتك في التسويق، ولا نبيعها لأي جهة.",
            ],
        ),
        (
            "ما يظهر للعامة",
            [
                "تعرض جداول المباريات ونتائجها معرّف اللاعب في اللعبة (Gamer Tag) فقط، ولا يظهر اسمك الكامل أو رقم جوالك.",
            ],
        ),
        (
            "ملفات تعريف الارتباط (الكوكيز)",
            [
                "تستخدم نماذج التصويت والتسجيل ملف تعريف ارتباط أمنيًا لحمايتها من الطلبات المزوّرة. وتستخدم صفحة التصويت ملفًا ثانيًا لمنع تكرار التصويت من المتصفح نفسه، وتنتهي صلاحيته بعد 14 يومًا. ويستخدم نموذجا التصويت والتسجيل أداة Cloudflare Turnstile للتحقق من أن المستخدم ليس برنامجًا آليًا.",
                "لا نستخدم ملفات تتبّع أو أدوات إعلانية.",
            ],
        ),
        (
            "أين تُحفظ البيانات ومن يطّلع عليها",
            [
                "تُحفظ البيانات على خوادم داخل المملكة العربية السعودية [يُؤكَّد بعد اعتماد الاستضافة]، ويمر الاتصال بالموقع عبر خدمة Cloudflare لحمايته وتسريعه.",
                "يطّلع على بيانات التسجيل فريق التنظيم المخوَّل فقط، وقد نشارك قوائم المشاركين والنتائج مع الاتحاد السعودي للرياضات الإلكترونية لأغراض تنظيم الفعالية دون غيرها.",
            ],
        ),
        (
            "مدة الاحتفاظ بالبيانات",
            [
                "نحذف بيانات اللاعبين والضيوف خلال [30–90] يومًا من انتهاء الفعالية.",
                "نحذف البيانات المؤقتة المرتبطة بالتصويت بعد 14 يومًا من إغلاقه، وتصبح البصمات المتبقية غير قابلة للربط بأي شخص عند حذف المفتاح السرّي مع بقية بيانات المشاركين.",
            ],
        ),
        (
            "حقوقك",
            [
                "يحق لك الاطلاع على بياناتك، وطلب تصحيحها أو حذفها، وسحب موافقتك في أي وقت.",
                "يمكنك الانسحاب من البطولة عبر رابط الإدارة الخاص بك، ولأي طلب آخر راسلنا على [البريد الإلكتروني للتواصل].",
            ],
        ),
        (
            "المشاركون دون 18 عامًا",
            [
                "[يُحدَّد بعد اعتماد سياسة مشاركة من هم دون 18 عامًا وموافقة ولي الأمر.]",
            ],
        ),
        (
            "تحديث هذه السياسة",
            [
                "قد نحدّث هذه السياسة عند الحاجة، ويظهر تاريخ آخر تحديث أعلى هذه الصفحة.",
            ],
        ),
    ],
    # System / errors (all DRAFT) --------------------------------------------
    "ERR_RETRY": "حدث خطأ مؤقت — يُرجى المحاولة مرة أخرى",
    "ERR_404": "الصفحة غير موجودة",
    # DRAFT — needs owner review (rehearsal 2026-12-07): expired form page, permission denied,
    # phone format, bye label, copy button
    "ERR_CSRF": "انتهت صلاحية الصفحة. أعد تحميلها ثم حاول مرة أخرى.",
    "ERR_RELOAD": "إعادة تحميل الصفحة",
    "ERR_403": "ليست لديك صلاحية لفتح هذه الصفحة",
    "ERR_BACK_STAFF": "العودة إلى لوحة الإدارة",
    "ERR_PHONE_INVALID": "أدخل رقم جوال سعودي صحيحًا، مثل 0512345678",
    "MATCH_BYE": "تأهّل مباشر",
    "REG_COPY_LINK": "نسخ الرابط",
    "REG_LINK_COPIED": "تم نسخ الرابط",
    "PHASE_SOON": "قريبًا — تابعونا",
}
