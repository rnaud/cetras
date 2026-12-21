(async function () {
  const res = await fetch("catalog.json");
  const catalog = await res.json();

  const screenWrap = document.getElementById("screen-wrap");
  const frame = document.getElementById("emu-frame");
  const nowTitle = document.getElementById("now-title");
  const nowGenre = document.getElementById("now-genre");
  const infoTitle = document.getElementById("info-title");
  const infoBadges = document.getElementById("info-badges");
  const infoTagline = document.getElementById("info-tagline");
  const infoControls = document.getElementById("info-controls");
  const dlBtn = document.getElementById("download-rom");
  const resetBtn = document.getElementById("reset-rom");
  const fsBtn = document.getElementById("fullscreen-btn");
  const playFullBtn = document.getElementById("play-full-btn");
  const shareBtn = document.getElementById("share-btn");
  const crtBtn = document.getElementById("crt-btn");
  const padToggleBtn = document.getElementById("pad-toggle-btn");
  const gamepadDeck = document.getElementById("gamepad-deck");
  const shelfContainer = document.getElementById("shelves");
  const tabs = document.querySelectorAll(".tab-btn");

  let current = null;
  let activeFilter = "all";
  let crtEnabled = false;
  let padVisible = true;

  function selectGame(game, pushUrl = true) {
    current = game;
    const url = `player.html?rom=${encodeURIComponent(game.rom)}&title=${encodeURIComponent(game.title)}`;
    frame.src = url;
    nowTitle.textContent = game.title;
    nowGenre.textContent = `${game.genre} · ${game.size}`;
    infoTitle.textContent = game.title;
    infoTagline.textContent = game.tagline;

    infoBadges.innerHTML = "";
    const meta = [game.genre, game.players, game.size, ...(game.badges || [])];
    meta.forEach((label, idx) => {
      const span = document.createElement("span");
      span.className = idx === 0 ? "badge gold" : "badge";
      span.textContent = label;
      infoBadges.appendChild(span);
    });

    infoControls.innerHTML = "";
    (game.controls || []).forEach(([key, action]) => {
      const li = document.createElement("li");
      li.innerHTML = `<kbd>${key}</kbd><span>${action}</span>`;
      infoControls.appendChild(li);
    });

    dlBtn.href = game.rom;
    dlBtn.download = game.rom.split("/").pop();

    document.querySelectorAll(".card").forEach((el) => {
      el.classList.toggle("active", el.dataset.id === game.id);
    });

    if (pushUrl) {
      const next = new URL(window.location.href);
      next.searchParams.set("game", game.id);
      window.history.replaceState({}, "", next.toString());
    }
  }

  function renderCard(game) {
    const card = document.createElement("article");
    card.className = "card" + (current && current.id === game.id ? " active" : "");
    card.dataset.id = game.id;

    const coverHtml = game.cover
      ? `<img src="${game.cover}" alt="${game.title} screenshot" loading="lazy" />`
      : `<div class="cover-fallback"><div class="cart-label">${game.title}</div><div class="cart-sub">${game.genre}</div></div>`;

    card.innerHTML = `
      <div class="cover">${coverHtml}</div>
      <div class="card-body">
        <div class="card-top">
          <h4>${game.title}</h4>
        </div>
        <div class="card-genre">${game.genre}</div>
        <p class="card-desc">${game.tagline}</p>
        <div class="card-foot">
          <span>${game.players}</span>
          <span>${game.size}</span>
        </div>
      </div>
    `;
    card.tabIndex = 0;
    card.addEventListener("click", () => {
      // Phones and handhelds play full page, where full screen and gamepads work best.
      if (padMode || coarse.matches) {
        launch(game);
        return;
      }
      selectGame(game);
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
    return card;
  }

  function renderShelves() {
    const groups = [
      { key: "showcase", title: "Showcase Games (Original Worlds + Bespoke HUDs)", sub: "7 full multi-stage SNES cartridges with Nano Banana 3 art" },
      { key: "liberation", title: "Libération Editions (0.15 – 0.21)", sub: "6 playable Paris campaign cartridges" },
      { key: "demo", title: "SNES PPU & Audio Tech Demos", sub: "11 hardware Mode 0–7, HDMA, 3D Polygon & SPC700 cartridges" }
    ];
    shelfContainer.innerHTML = "";
    groups.forEach((g) => {
      if (activeFilter !== "all" && activeFilter !== g.key) return;
      const items = catalog.filter((c) => c.category === g.key);
      if (!items.length) return;
      const sec = document.createElement("section");
      sec.innerHTML = `
        <div class="shelf-header">
          <h3>${g.title}</h3>
          <span>${g.sub}</span>
        </div>
      `;
      const grid = document.createElement("div");
      grid.className = "grid";
      items.forEach((item) => grid.appendChild(renderCard(item)));
      sec.appendChild(grid);
      shelfContainer.appendChild(sec);
    });
  }

  // Tactile below-the-game SNES controller deck -> postMessage to EmulatorJS iframe (multi-touch safe!)
  function sendPad(btnIdx, pressed) {
    if (frame && frame.contentWindow) {
      frame.contentWindow.postMessage({ type: "cetras-pad", button: btnIdx, pressed: !!pressed }, "*");
    }
  }

  const activePointers = new Map();
  gamepadDeck.querySelectorAll("[data-btn]").forEach((el) => {
    const btnIdx = Number(el.dataset.btn);
    el.addEventListener("pointerdown", (e) => {
      e.preventDefault();
      if (el.setPointerCapture) {
        try { el.setPointerCapture(e.pointerId); } catch (_) {}
      }
      activePointers.set(e.pointerId, { el, btnIdx });
      el.classList.add("pressed");
      sendPad(btnIdx, true);
    });
    const release = (e) => {
      const rec = activePointers.get(e.pointerId);
      if (!rec) return;
      activePointers.delete(e.pointerId);
      rec.el.classList.remove("pressed");
      sendPad(rec.btnIdx, false);
    };
    el.addEventListener("pointerup", release);
    el.addEventListener("pointercancel", release);
    el.addEventListener("lostpointercapture", release);
  });

  crtBtn.addEventListener("click", () => {
    crtEnabled = !crtEnabled;
    screenWrap.classList.toggle("crt-on", crtEnabled);
    crtBtn.classList.toggle("active-toggle", crtEnabled);
    crtBtn.setAttribute("aria-pressed", String(crtEnabled));
    crtBtn.textContent = crtEnabled ? "CRT: On" : "CRT: Off";
  });

  padToggleBtn.addEventListener("click", () => {
    padVisible = !padVisible;
    gamepadDeck.classList.toggle("hidden", !padVisible);
    padToggleBtn.classList.toggle("active-toggle", padVisible);
    padToggleBtn.setAttribute("aria-pressed", String(padVisible));
    padToggleBtn.textContent = padVisible ? "Gamepad: On" : "Gamepad: Off";
  });

  tabs.forEach((btn) => {
    btn.addEventListener("click", () => {
      activeFilter = btn.dataset.filter;
      tabs.forEach((t) => t.classList.toggle("active", t === btn));
      renderShelves();
    });
  });

  resetBtn.addEventListener("click", () => {
    if (current) selectGame(current, false);
  });

  fsBtn.addEventListener("click", () => {
    if (screenWrap.requestFullscreen) screenWrap.requestFullscreen();
  });

  shareBtn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      shareBtn.textContent = "Copied Link!";
      setTimeout(() => (shareBtn.textContent = "Copy Link"), 1600);
    } catch (_) {
      window.prompt("Share this cartridge link:", window.location.href);
    }
  });

  const requested = new URLSearchParams(window.location.search).get("game");
  const initial = catalog.find((c) => c.id === requested) || catalog[0];
  renderShelves();
  selectGame(initial, false);

  // ---- Handhelds and controllers -------------------------------------------------
  // The first controller press turns the page into a shelf of covers: the D-pad or
  // left stick picks a game, L and R change the category, A or START plays it full page.
  // Buttons follow the standard Gamepad mapping: 0 bottom, 1 right, 4 L, 5 R, 9 START,
  // 12-15 D-pad up, down, left, right.
  function playUrl(game) {
    return `player.html?rom=${encodeURIComponent(game.rom)}&title=${encodeURIComponent(game.title)}` +
           `&game=${encodeURIComponent(game.id)}`;
  }

  function launch(game) {
    window.location.href = playUrl(game);
  }

  function visibleCards() {
    return Array.from(document.querySelectorAll(".card"));
  }

  let focused = null;
  function focusCard(card) {
    if (!card) return;
    if (focused) focused.classList.remove("focused");
    focused = card;
    card.classList.add("focused");
    card.focus({ preventScroll: true });
    card.scrollIntoView({ block: "center", behavior: "smooth" });
  }

  // The nearest card whose centre lies in the pressed direction.
  function moveFocus(dx, dy) {
    const cards = visibleCards();
    if (!cards.length) return;
    if (!focused || !cards.includes(focused)) {
      focusCard(cards.find((c) => c.dataset.id === (current && current.id)) || cards[0]);
      return;
    }
    const a = focused.getBoundingClientRect();
    const ax = a.left + a.width / 2, ay = a.top + a.height / 2;
    let best = null, bestScore = Infinity;
    cards.forEach((c) => {
      if (c === focused) return;
      const b = c.getBoundingClientRect();
      const vx = b.left + b.width / 2 - ax, vy = b.top + b.height / 2 - ay;
      const along = vx * dx + vy * dy;
      if (along <= 1) return;
      const across = Math.abs(vx * dy - vy * dx);
      const score = along + across * 3;
      if (score < bestScore) { bestScore = score; best = c; }
    });
    if (!best && dy === 0) {
      // Left and right run on in reading order at the end of a row.
      const i = cards.indexOf(focused) + dx;
      if (i >= 0 && i < cards.length) best = cards[i];
    }
    if (best) focusCard(best);
  }

  let padMode = false;
  const coarse = window.matchMedia("(pointer: coarse)");
  function enterPadMode() {
    if (padMode) return;
    padMode = true;
    document.body.classList.add("pad-mode");
    frame.src = "about:blank"; // the preview would hear the same controller
    moveFocus(0, 0);
  }

  function switchTab(step) {
    const list = Array.from(tabs);
    const i = list.findIndex((t) => t.classList.contains("active"));
    const next = list[(i + step + list.length) % list.length];
    next.click();
    focused = null;
    moveFocus(0, 0);
  }

  const prev = {};
  let repeatAt = 0;
  function padLoop(now) {
    const pads = navigator.getGamepads ? Array.from(navigator.getGamepads()).filter(Boolean) : [];
    pads.forEach((pad) => {
      const down = (i) => !!(pad.buttons[i] && pad.buttons[i].pressed);
      const ax = pad.axes[0] || 0, ay = pad.axes[1] || 0;
      const dir = {
        up: down(12) || ay < -0.5, down: down(13) || ay > 0.5,
        left: down(14) || ax < -0.5, right: down(15) || ax > 0.5
      };
      const was = prev[pad.index] || {};
      const pressed = (k, v) => v && !was[k];
      const any = pad.buttons.some((b) => b.pressed) || dir.up || dir.down || dir.left || dir.right;
      if (any && !padMode) {
        enterPadMode();
      } else if (padMode) {
        const held = dir.up || dir.down || dir.left || dir.right;
        const fresh = ["up", "down", "left", "right"].some((k) => pressed(k, dir[k]));
        if (fresh || (held && now > repeatAt)) {
          repeatAt = now + (fresh ? 400 : 150);
          if (dir.up) moveFocus(0, -1);
          else if (dir.down) moveFocus(0, 1);
          else if (dir.left) moveFocus(-1, 0);
          else if (dir.right) moveFocus(1, 0);
        }
        if (pressed("a", down(0)) || pressed("start", down(9))) {
          const game = focused && catalog.find((c) => c.id === focused.dataset.id);
          if (game) launch(game);
        }
        if (pressed("l", down(4))) switchTab(-1);
        if (pressed("r", down(5))) switchTab(1);
      }
      prev[pad.index] = Object.assign({}, dir, {
        a: down(0), start: down(9), l: down(4), r: down(5)
      });
    });
    requestAnimationFrame(padLoop);
  }
  requestAnimationFrame(padLoop);

  // Keyboard on the shelf in pad mode: arrows move, Enter plays.
  document.addEventListener("keydown", (e) => {
    if (!padMode) return;
    const moves = { ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] };
    if (moves[e.key]) { e.preventDefault(); moveFocus(...moves[e.key]); }
    if (e.key === "Enter" && focused) {
      const game = catalog.find((c) => c.id === focused.dataset.id);
      if (game) launch(game);
    }
  });

  playFullBtn.addEventListener("click", () => { if (current) launch(current); });

  // Returning from a game with SELECT + START keeps the controller shelf.
  if (requested && navigator.getGamepads &&
      Array.from(navigator.getGamepads()).some(Boolean)) {
    enterPadMode();
  }
})();
