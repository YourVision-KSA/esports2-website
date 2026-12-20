/* Arena Night motion (docs/frontend.md rev 3.1 motion spec).
   Vanilla JS, no dependencies. Everything respects prefers-reduced-motion.
   The page works fully without this file (progressive enhancement). */
(function () {
  "use strict";
  var still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---- countdown: ticks toward [data-countdown] (ISO date). Absent = "--". */
  var cd = document.querySelector("[data-countdown]");
  if (cd) {
    var target = Date.parse(cd.getAttribute("data-countdown"));
    var cells = {
      d: cd.querySelector("[data-cd=d]"),
      h: cd.querySelector("[data-cd=h]"),
      m: cd.querySelector("[data-cd=m]"),
      s: cd.querySelector("[data-cd=s]"),
    };
    var pad = function (n) { return (n < 10 ? "0" : "") + n; };
    var tick = function () {
      var left = target - Date.now();
      if (isNaN(left) || left < 0) left = 0;
      var sec = Math.floor(left / 1000);
      if (cells.d) cells.d.textContent = String(Math.floor(sec / 86400));
      if (cells.h) cells.h.textContent = pad(Math.floor((sec % 86400) / 3600));
      if (cells.m) cells.m.textContent = pad(Math.floor((sec % 3600) / 60));
      if (cells.s) cells.s.textContent = pad(sec % 60);
    };
    tick();
    setInterval(tick, 1000);
  }

  /* ---- print buttons: [data-print] opens the browser's print dialog. A listener here,
     not an inline onclick: the production CSP has no 'unsafe-inline', so inline handlers
     never run (badge pages, review 2026-12-07). */
  document.querySelectorAll("[data-print]").forEach(function (btn) {
    btn.addEventListener("click", function () { window.print(); });
  });

  /* ---- copy buttons: [data-copy="#id"] copies that element's text (the manage link on the
     registration page). The button ships `hidden` and is shown only here, so a browser
     without JavaScript never sees a button that does nothing. navigator.clipboard needs a
     secure context; the fallback selects the text and uses execCommand("copy"). The
     confirmation goes to the sibling .copy-status (a role="status" live region). */
  document.querySelectorAll("[data-copy]").forEach(function (btn) {
    var source = document.querySelector(btn.getAttribute("data-copy"));
    if (!source) return;
    var status = btn.parentNode.querySelector(".copy-status");
    var done = function () {
      if (status) {
        status.textContent = btn.getAttribute("data-copied") || "";
        setTimeout(function () { status.textContent = ""; }, 4000);
      }
    };
    var fallback = function () {
      var range = document.createRange();
      range.selectNodeContents(source);
      var sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range); // leaves the link selected: the visitor can copy it by hand if this fails
      try { if (document.execCommand("copy")) done(); } catch (e) { /* selection stays */ }
    };
    btn.hidden = false;
    btn.addEventListener("click", function () {
      var text = source.textContent.trim();
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(text).then(done, fallback);
      } else {
        fallback();
      }
    });
  });

  /* ---- form errors: a rejected submit reloads the page at the top, but the error sits
     mid-page under its field — jump there and focus the field so the visitor lands where
     the fix is. The top error box (.error[role=alert]) wins over field errors: it explains
     the whole-form problem (e.g. no game picked). */
  var firstError = document.querySelector(".error[role='alert'], .errorlist");
  var focusGrid = firstError && document.getElementById(firstError.getAttribute("data-focus-target") || "");
  var gridRadio = focusGrid && (focusGrid.querySelector("input:checked") || focusGrid.querySelector("input"));
  if (gridRadio) {
    /* The vote page's "pick a game" alert holds no input: focus the game grid instead (the
       ticked radio if any, else the first). The alert stays in view when the radio is in
       the first row; a ticked radio further down is centred. */
    gridRadio.focus({ preventScroll: true });
    var firstCard = focusGrid.querySelector("input") === gridRadio;
    (firstCard ? firstError : gridRadio.closest("label") || gridRadio)
      .scrollIntoView({ block: firstCard ? "start" : "center" });
  } else if (firstError) {
    var errWrap = firstError.closest(".field, fieldset") || firstError;
    /* No behavior given: the html scroll-behavior rule decides (smooth; instant
       under prefers-reduced-motion) — same as every other scroll on the site. */
    errWrap.scrollIntoView({ block: "center" });
    var errInput = errWrap.querySelector("input, select, textarea");
    if (errInput) errInput.focus({ preventScroll: true });
  }

  /* ---- vote team question: the team-size row [data-team-size] shows only after the
     "yes" answer. Ships visible (progressive enhancement): without JS the server simply
     discards a size posted with "no" (voting/forms.py clean). */
  var sizeRow = document.querySelector("[data-team-size]");
  if (sizeRow) {
    var yesRadio = document.querySelector('input[name="has_team"][value="yes"]');
    var sizeSelect = sizeRow.querySelector("select");
    /* The select is required only while it is shown: a hidden required field would block
       the submit with no way to fill it. The server rule stays (voting/forms.py clean). */
    var syncTeam = function () {
      var yes = !!(yesRadio && yesRadio.checked);
      sizeRow.hidden = !yes;
      if (!sizeSelect) return;
      sizeSelect.required = yes;
      if (yes) sizeSelect.setAttribute("aria-required", "true");
      else sizeSelect.removeAttribute("aria-required");
    };
    document.querySelectorAll('input[name="has_team"]').forEach(function (radio) {
      radio.addEventListener("change", syncTeam);
    });
    syncTeam();
  }

  if (!("IntersectionObserver" in window)) return;

  /* ---- section reveals: .reveal rises+fades on first entry. */
  if (!still) {
    var ro = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) { e.target.classList.add("in"); ro.unobserve(e.target); }
      });
    }, { rootMargin: "0px 0px -60px 0px" });
    document.querySelectorAll(".reveal").forEach(function (el) { ro.observe(el); });
  } else {
    document.querySelectorAll(".reveal").forEach(function (el) { el.classList.add("in"); });
  }

  /* ---- stats count-up: [data-count] animates 0 -> value on first view. */
  var co = new IntersectionObserver(function (entries) {
    entries.forEach(function (e) {
      if (!e.isIntersecting) return;
      co.unobserve(e.target);
      var el = e.target;
      var end = parseInt(el.getAttribute("data-count"), 10);
      if (isNaN(end) || still) { el.textContent = el.getAttribute("data-count"); return; }
      var t0 = performance.now(), dur = 1100;
      (function step(now) {
        var k = Math.min((now - t0) / dur, 1);
        el.textContent = String(Math.round(end * (1 - Math.pow(1 - k, 3))));
        if (k < 1) requestAnimationFrame(step);
      })(t0);
    });
  }, { threshold: 0.6 });
  document.querySelectorAll("[data-count]").forEach(function (el) { co.observe(el); });
})();
