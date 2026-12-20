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
    card.addEventListener("click", () => {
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
})();
