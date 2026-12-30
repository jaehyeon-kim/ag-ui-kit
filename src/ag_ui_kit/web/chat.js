// What the page of a chat does without the server: copying, the button of a code block, links
// that open in a tab of their own, speech, and the frames around the pages of the agent.
window.agk ??= {
  async copy(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // A page over http:// has no clipboard, and a browser may refuse it to a frame. Then
      // the text is copied from a box that nobody sees.
    }
    const box = document.createElement("textarea");
    box.value = text;
    box.style.position = "fixed";
    box.style.opacity = "0";
    document.body.append(box);
    box.select();
    try {
      return document.execCommand("copy");
    } catch {
      return false;
    } finally {
      box.remove();
    }
  },

  // Copies for a button, which says for two seconds that it did, if the browser let it
  async press(event, text, copiedLabel) {
    const button = event.currentTarget;
    const sign = button.querySelector("i");
    const before = [button.ariaLabel, sign.textContent];
    if (before[0] === copiedLabel) return;
    const show = (label, icon) => {
      button.ariaLabel = button.title = label;
      sign.textContent = icon;
    };
    if (!(await window.agk.copy(text))) return;
    show(copiedLabel, "check");
    setTimeout(() => show(...before), 2000);
  },

  // Remembers in which box of a card the user types. Drawing the card again puts a new box in
  // its place, and the cursor would be lost.
  boxWithCursor: null,
  followCursor() {
    if (window.agk.followsCursor) return;
    window.agk.followsCursor = true;
    document.addEventListener("focusin", ({ target }) => {
      const box = target.closest?.("[data-agk-box]");
      const view = target.closest?.(".agk-item");
      window.agk.boxWithCursor = box && view && { name: box.dataset.agkBox, view, target };
    });
  },

  // Puts the cursor back after a card was drawn again, unless the user has gone elsewhere
  goBack(view) {
    const last = window.agk.boxWithCursor;
    if (!last || last.view !== view || last.target.isConnected) return;
    if (document.activeElement && document.activeElement !== document.body) return;
    for (const box of view.querySelectorAll("[data-agk-box]")) {
      if (box.dataset.agkBox !== last.name) continue;
      const field = box.matches("input, textarea") ? box : box.querySelector("input:not(.hidden), textarea");
      (field ?? box).focus();
      if (field?.type === "text" || field?.tagName === "TEXTAREA") {
        field.setSelectionRange(field.value.length, field.value.length);
      }
      return;
    }
  },

  // Completes the code blocks and the links of a chat, also after an answer has grown
  watch(area, copyLabel, copiedLabel) {
    const add = () => {
      const blocks = area.querySelectorAll(".agk-markdown:not(.agk-code *) .codehilite:not(:has(> .agk-copy))");
      for (const block of blocks) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "agk-copy";
        button.ariaLabel = button.title = copyLabel;
        const sign = document.createElement("i");
        sign.className = "material-symbols-rounded";
        sign.ariaHidden = "true";
        sign.textContent = "content_copy";
        button.append(sign);
        button.addEventListener("click", (event) =>
          window.agk.press(event, block.querySelector("pre").innerText, copiedLabel),
        );
        block.prepend(button);
      }
      // In the same tab a link would end the chat. The sanitizer of the browser takes the
      // attribute away, so it cannot come with the text.
      for (const link of area.querySelectorAll(".agk-markdown a[href]:not([target])")) {
        link.target = "_blank";
        link.rel = "noopener noreferrer";
      }
      for (const place of area.querySelectorAll("time.agk-time:empty")) {
        const date = new Date(place.dateTime);
        const isToday = date.toDateString() === new Date().toDateString();
        const time = { hour: "2-digit", minute: "2-digit" };
        const day = isToday ? {} : { year: "numeric", month: "short", day: "numeric" };
        place.textContent = date.toLocaleString([], { ...day, ...time });
        place.title = date.toLocaleString();
      }
    };
    new MutationObserver(add).observe(area, { childList: true, subtree: true });
    add();
    window.agk.followCursor();
    window.agk.hearTabs();
  },

  // Takes files that the user drops on a chat or pastes into it
  takeFiles(chat, loader) {
    const holdsFiles = (event) => event.dataTransfer?.types.includes("Files");
    const add = (files) => runMethod(loader, "addFiles", [[...files]]);
    const mark = (on) => chat.toggleAttribute("data-dropping", on);
    chat.addEventListener("dragover", (event) => {
      if (!holdsFiles(event)) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = "copy";
      mark(true);
    });
    chat.addEventListener("dragleave", (event) => {
      if (!chat.contains(event.relatedTarget)) mark(false);
    });
    chat.addEventListener("drop", (event) => {
      mark(false);
      if (!holdsFiles(event)) return;
      event.preventDefault();
      add(event.dataTransfer.files);
    });
    chat.addEventListener("paste", (event) => {
      const files = event.clipboardData?.files ?? [];
      // A copied table comes as text and as a picture of it, and the text is what is meant
      if (!files.length || event.clipboardData.types.includes("text/plain")) return;
      event.preventDefault();
      add(files);
    });
  },

  // Passes the keys on that move through the open list above the message box
  listKey(event, emit) {
    const keys = ["ArrowDown", "ArrowUp", "Tab", "Escape"];
    const isOpen = event.target.getAttribute("aria-expanded") === "true";
    if (!isOpen || !keys.includes(event.key) || event.shiftKey || event.isComposing) return;
    event.preventDefault();
    event.stopPropagation();
    emit(event.key);
  },

  // Brings the last message back with the key Up in an empty box, and scrolls the chat with
  // Page Up and Page Down, for which the user would otherwise leave the box
  boxKey(event, emit) {
    if (event.isComposing || event.shiftKey || event.ctrlKey || event.altKey || event.metaKey) return;
    if (event.key === "ArrowUp" && !event.target.value && !event.target.readOnly) {
      event.preventDefault();
      return emit();
    }
    const way = { PageUp: -1, PageDown: 1 }[event.key];
    if (!way) return;
    event.preventDefault();
    const area = event.target.closest(".agk-chat").querySelector(".agk-area");
    area.scrollBy({ top: way * area.clientHeight * 0.85 });
  },

  // Shows the button that asks for notices, while the browser has no answer of the user
  offerNotices(button) {
    const canAsk = window.isSecureContext && window.Notification?.permission === "default";
    button?.toggleAttribute("data-offered", !!canAsk);
  },
  async allowNotices(button) {
    await Notification.requestPermission();
    window.agk.offerNotices(button);
  },

  // Keeps when another tab had a conversation in front. Its message can come before this tab
  // hears of the answer itself.
  heard: {},
  hearTabs() {
    if (window.agk.tabs) return;
    window.agk.tabs = new BroadcastChannel("ag-ui-kit");
    window.agk.tabs.addEventListener("message", ({ data }) => {
      window.agk.heard[data] = Date.now();
    });
  },

  // Says that something happened in a conversation, unless the user has the chat in front, in
  // this tab or in another one
  async notice(place, { title, text, conversation }) {
    const isInFront = () => !document.hidden && document.hasFocus();
    window.agk.hearTabs();
    if (isInFront()) return window.agk.tabs.postMessage(conversation);
    const start = Date.now() - 500;
    await new Promise((resolve) => setTimeout(resolve, 500));
    if (window.agk.heard[conversation] >= start || isInFront()) return;
    window.agk.markTab();
    if (window.Notification?.permission !== "granted") return;
    try {
      const notice = new Notification(title, { body: text, tag: conversation });
      notice.onclick = () => {
        window.focus();
        notice.close();
        place.dispatchEvent(new CustomEvent("notice", { detail: conversation }));
      };
    } catch {
      // Chrome on Android shows none that comes from a page, so only the title says it
    }
  },

  // Puts a sign before the title of the tab until the user is back. The chat may change the
  // title meanwhile.
  mark: null,
  markTab() {
    if (window.agk.mark) return;
    const sign = "\u25CF ";
    const show = () => {
      if (!document.title.startsWith(sign)) document.title = sign + document.title;
    };
    show();
    window.agk.mark = new MutationObserver(show);
    window.agk.mark.observe(document.head, { childList: true, subtree: true, characterData: true });
    const end = () => {
      if (document.hidden || !document.hasFocus()) return;
      window.removeEventListener("focus", end);
      document.removeEventListener("visibilitychange", end);
      window.agk.mark.disconnect();
      window.agk.mark = null;
      if (document.title.startsWith(sign)) document.title = document.title.slice(sign.length);
    };
    window.addEventListener("focus", end);
    document.addEventListener("visibilitychange", end);
  },

  // Records what the user says, until a second press, the time limit or Escape, which discards
  // it. Each change of the state goes to `line` as an event.
  recording: null,
  async record(button, line, address, seconds) {
    const say = (state) => line.dispatchEvent(new CustomEvent("voice", { detail: state }));
    if (button.ariaBusy === "true") return say("cancel");
    const earlier = window.agk.recording;
    earlier?.end(earlier.button === button);
    if (earlier?.button === button) return;
    if (!window.isSecureContext) return say("insecure");
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) return say("missing");
    // Otherwise the microphone would hear the answer
    window.agk.speaking?.end();

    let stream, recorder, timer;
    let isKept = true;
    let isOver = false;
    const clear = () => {
      isOver = true;
      clearInterval(timer);
      document.removeEventListener("keydown", onKey, true);
      window.removeEventListener("pagehide", onLeave);
      stream?.getTracks().forEach((track) => track.stop());
      if (window.agk.recording === job) window.agk.recording = null;
    };
    const job = {
      button,
      end(keep) {
        if (isOver) return;
        isKept = keep;
        if (recorder) return recorder.stop();
        clear();
        say("idle");
      },
    };
    const onLeave = () => job.end(false);
    const onKey = (event) => {
      if (event.key !== "Escape") return;
      // It would close the panel of the chat too
      event.preventDefault();
      event.stopPropagation();
      job.end(false);
    };
    window.agk.recording = job;
    document.addEventListener("keydown", onKey, true);
    window.addEventListener("pagehide", onLeave);
    say("asking");
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (error) {
      const wasOver = isOver;
      clear();
      if (!wasOver) say(/NotAllowed|Security/.test(error.name) ? "refused" : "missing");
      return;
    }
    if (isOver) return clear();
    const kinds = ["audio/webm;codecs=opus", "audio/mp4", "audio/ogg;codecs=opus"];
    const mimeType = kinds.find((kind) => MediaRecorder.isTypeSupported(kind));
    try {
      recorder = new MediaRecorder(stream, { mimeType, audioBitsPerSecond: 32000 });
      recorder.start();
    } catch {
      // Otherwise the microphone would stay on
      clear();
      return say("missing");
    }
    const pieces = [];
    recorder.ondataavailable = (event) => pieces.push(event.data);
    recorder.onstop = async () => {
      clear();
      if (!isKept) return say("idle");
      say("sending");
      const body = new Blob(pieces, { type: recorder.mimeType.split(";")[0] });
      try {
        const url = `${window.path_prefix ?? ""}${address}`;
        const answer = await fetch(url, { method: "POST", body });
        // 409 means that the user gave up. A server in front of the chat has its own answers
        if (![202, 409].includes(answer.status)) say("lost");
      } catch {
        say("lost");
      }
    };
    say("listening");
    let passed = 0;
    timer = setInterval(() => {
      passed += 1;
      // Nobody can stop a microphone whose button is gone
      if (!button.getClientRects().length) job.end(false);
      else if (passed >= seconds) job.end(true);
    }, 1000);
  },

  // Reads the answer above a button aloud. A second press stops it.
  speaking: null,
  async speak(button, line, language, stopLabel) {
    const earlier = window.agk.speaking;
    earlier?.end();
    if (earlier?.button === button) return;
    const say = (state) => line.dispatchEvent(new CustomEvent("voice", { detail: state }));
    const speech = window.speechSynthesis;
    const sign = button.querySelector("i");
    const before = [button.ariaLabel, sign.textContent];
    let isOver = false;
    const show = (label, icon, isPressed) => {
      button.ariaLabel = button.title = label;
      button.ariaPressed = String(isPressed);
      sign.textContent = icon;
    };
    const end = () => {
      if (isOver) return;
      isOver = true;
      clearInterval(timer);
      window.removeEventListener("pagehide", end);
      speech?.cancel();
      show(...before, false);
      if (window.agk.speaking === job) window.agk.speaking = null;
    };
    // The list of a job keeps its parts, which some browsers otherwise forget half way
    const job = { button, end, parts: [] };
    const timer = setInterval(() => button.getClientRects().length || end(), 1000);
    window.agk.speaking = job;
    window.addEventListener("pagehide", end);
    show(stopLabel, "stop", true);

    const voice = await window.agk.voice(language || navigator.language);
    if (isOver) return;
    if (!voice) {
      end();
      return say("voiceless");
    }
    say("reading");
    const item = button.closest(".agk-item").querySelector(".agk-markdown");
    const words = new Intl.Segmenter(voice.lang.replace("_", "-"), { granularity: "sentence" });
    for (const block of window.agk.spoken(item)) {
      // A browser may stop in the middle of a long text
      for (const { segment } of words.segment(block)) {
        const part = new SpeechSynthesisUtterance(segment);
        part.voice = voice;
        part.lang = voice.lang;
        part.onerror = end;
        job.parts.push(part);
      }
    }
    if (!job.parts.length) return end();
    job.parts.at(-1).onend = end;
    speech.cancel();
    job.parts.forEach((part) => speech.speak(part));
  },

  // Finds a voice of this device for a language. Others send the text to a server.
  async voice(language) {
    const speech = window.speechSynthesis;
    if (!speech) return null;
    // Some browsers load the list only when a page asks for it
    if (!speech.getVoices().length) {
      await new Promise((resolve) => {
        speech.addEventListener("voiceschanged", resolve, { once: true });
        setTimeout(resolve, 1000);
      });
    }
    const name = (tag) => tag.replace("_", "-").toLowerCase();
    const short = (tag) => name(tag).split("-")[0];
    const voices = speech
      .getVoices()
      .filter((voice) => voice.localService && short(voice.lang) === short(language));
    const exact = voices.filter((voice) => name(voice.lang) === name(language));
    const found = exact.length ? exact : voices;
    return found.find((voice) => voice.default) ?? found[0] ?? null;
  },

  // Lists the texts of an answer, one for each paragraph, line or cell, without its code blocks
  spoken(item) {
    const texts = [];
    let last = null;
    const walker = document.createTreeWalker(item, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const parent = walker.currentNode.parentElement;
      if (parent.closest("pre, button, [aria-hidden=true]")) continue;
      const block = parent.closest("p, li, td, th, h1, h2, h3, h4, h5, h6, blockquote");
      if (block !== last || !texts.length) texts.push("");
      last = block;
      texts[texts.length - 1] += walker.currentNode.data;
    }
    return texts.map((text) => text.trim()).filter(Boolean);
  },

  // The open pages of the agent, by the window of their frame
  pages: new Map(),

  // Counts the requests of all pages, so that no page gets the answer to another one
  requests: 0,

  // Opens a page in a frame without an origin. What the page says reaches the server as an event
  // of its place, and only when it has the shape of a message of MCP Apps.
  openPage(place, page) {
    window.agk.hearPages();
    const { pages } = window.agk;
    for (const [key, entry] of pages) {
      if (entry.place === place || !entry.place.isConnected) pages.delete(key);
    }
    const query = new URLSearchParams({
      connect: page.connectsTo.join(" "),
      load: page.loadsFrom.join(" "),
    });
    const frame = document.createElement("iframe");
    frame.setAttribute("sandbox", "allow-scripts allow-forms");
    frame.referrerPolicy = "no-referrer";
    frame.title = page.title;
    frame.src = `${window.path_prefix ?? ""}${page.address}?${query}`;
    place.replaceChildren(frame);
    const entry = { place, frame, page, isReady: false, waiting: new Map() };
    pages.set(frame.contentWindow, entry);
    const app = place.closest(".agk-app");
    const leave = () => window.agk.fillWindow(window.agk.pageAt(place), false);
    if (app.classList.contains("agk-app-full")) window.agk.setFull(app, false);
    window.agk.offerFull(entry);
    // The Escape key, when the chat has the focus and not the page
    app.oncancel = (event) => {
      event.preventDefault();
      leave();
    };
    app.onclose = () => app.open || leave();
    setTimeout(() => {
      if (!entry.isShown && frame.isConnected) window.agk.tellPlace(entry, { state: "failed" });
    }, 15000);
  },

  pageAt(place) {
    return [...window.agk.pages.values()].find((entry) => entry.place === place);
  },

  // Tells whether a page may fill the window. A page says itself which modes it has, and one
  // that says nothing may ask for each.
  mayFill({ page, modes }) {
    const known = page.modes ?? modes;
    return Boolean(page.fullScreen && (!known || known.includes("fullscreen")));
  },

  // Shows the button for the full screen, when the page says that it is made for it
  offerFull(entry) {
    const known = entry.page.modes ?? entry.modes;
    const isMade = known?.includes("fullscreen") || entry.page.prefersFullScreen;
    const app = entry.place.closest(".agk-app");
    app.classList.toggle("agk-app-fills", Boolean(isMade) && window.agk.mayFill(entry));
  },

  fillFrom(event, isLarge) {
    const place = event.currentTarget.closest(".agk-app").querySelector(".agk-app-place");
    window.agk.fillWindow(window.agk.pageAt(place), isLarge);
  },

  // Puts a page above all else or back into the chat. A frame that moves to another place of
  // the document loads again, and a dialog that opens stays where it is.
  setFull(app, isLarge) {
    const around = app.parentElement;
    around.style.minHeight = isLarge ? `${app.offsetHeight}px` : "";
    app.classList.toggle("agk-app-full", isLarge);
    app.setAttribute("role", isLarge ? "dialog" : "group");
    if (app.open) app.close();
    if (isLarge) app.showModal();
    else app.setAttribute("open", "");
  },

  fillWindow(entry, isLarge) {
    if (!entry || Boolean(entry.isLarge) === isLarge) return;
    if (isLarge && !window.agk.mayFill(entry)) return;
    entry.isLarge = isLarge;
    window.agk.setFull(entry.place.closest(".agk-app"), isLarge);
    if (isLarge) entry.frame.style.height = "";
    else window.agk.sizePage(entry);
    const params = window.agk.modeOf(entry);
    if (entry.isReady) {
      window.agk.sendPage(entry, { method: "ui/notifications/host-context-changed", params });
    }
  },

  modeOf(entry) {
    const { frame, page } = entry;
    const width = frame.clientWidth;
    return {
      displayMode: entry.isLarge ? "fullscreen" : "inline",
      availableDisplayModes: window.agk.mayFill(entry) ? ["inline", "fullscreen"] : ["inline"],
      containerDimensions: entry.isLarge
        ? { width, height: frame.clientHeight }
        : { width, maxHeight: page.tallest },
    };
  },

  // Tells an app how its tool call has ended, once it listens
  endCall(place, reason) {
    const entry = window.agk.pageAt(place);
    if (!entry) return;
    entry.ending = reason
      ? { method: "ui/notifications/tool-cancelled", params: { reason } }
      : { method: "ui/notifications/tool-result", params: entry.page.result };
    if (entry.isReady) window.agk.sendPage(entry, entry.ending);
  },

  // Asks an app to save its work, and waits for its answer or until the time is over
  closePage(place, seconds) {
    const entry = window.agk.pageAt(place);
    if (!entry?.isReady || !entry.page.isApp) return null;
    entry.leaving ??= new Promise((resolve) => {
      const id = `agk-${(window.agk.requests += 1)}`;
      entry.goodbye = { id, resolve: () => resolve(null) };
      const params = { reason: "The page is removed from the chat" };
      window.agk.sendPage(entry, { id, method: "ui/resource-teardown", params });
      setTimeout(entry.goodbye.resolve, seconds * 1000);
    });
    return entry.leaving;
  },

  tellPlace(entry, detail) {
    entry.place.dispatchEvent(new CustomEvent("page", { detail }));
  },

  // Hears all pages with one listener. A message counts by the window that it comes from.
  hearPages() {
    if (window.agk.hearsPages) return;
    window.agk.hearsPages = true;
    window.addEventListener("message", (event) => {
      const entry = window.agk.pages.get(event.source);
      const { data } = event;
      if (!entry || event.origin !== "null" || data?.jsonrpc !== "2.0") return;
      if (typeof data.method === "string") window.agk.hearPage(entry, data);
      else if (entry.goodbye && data.id === entry.goodbye.id) entry.goodbye.resolve();
    });
    for (const name of ["click", "auxclick"]) {
      document.addEventListener(name, (event) => window.agk.pressAnswer(event), true);
    }
    // The chat may go dark while a page is open
    new MutationObserver(() => {
      for (const entry of window.agk.pages.values()) {
        const params = window.agk.lookFor(entry);
        const text = JSON.stringify(params);
        if (!entry.isReady || entry.look === text) continue;
        entry.look = text;
        window.agk.sendPage(entry, { method: "ui/notifications/host-context-changed", params });
      }
    }).observe(document.body, { attributes: true, attributeFilter: ["class"] });
  },

  // The questions of the pages, by the button that agrees
  asked: new WeakMap(),

  // Watches the button that agrees to what a page asks for. A page decides how high its frame
  // is, and so where the button lies. It could put it below a pointer that is about to click, so
  // the button works only after it has stood still for a second without a press.
  askUser(button) {
    const known = window.agk.asked.get(button);
    if (known) return known;
    const start = performance.now();
    const asked = { shown: start, still: start, spot: "" };
    window.agk.asked.set(button, asked);
    const app = button.closest(".agk-app");
    const place = app.querySelector(".agk-app-place");
    const words = app.querySelector(".agk-app-words");
    const entry = [...window.agk.pages.values()].find((page) => page.place === place);
    if (entry) entry.asking = button;
    const look = () => {
      if (!button.isConnected) {
        if (entry?.asking !== button) return;
        entry.asking = null;
        return window.agk.sizePage(entry);
      }
      const { x, y } = button.getBoundingClientRect();
      const spot = `${Math.round(x)} ${Math.round(y)}`;
      if (spot !== asked.spot) [asked.spot, asked.still] = [spot, performance.now()];
      const waits = String(performance.now() - asked.still < 1000);
      if (button.ariaDisabled !== waits) button.ariaDisabled = waits;
      const isLong = words.scrollHeight > words.clientHeight + 1;
      app.classList.toggle("agk-app-long", isLong);
      requestAnimationFrame(look);
    };
    look();
    return asked;
  },

  // Stops a press that comes too early, and starts the second again. A key goes to the button
  // that has the focus, wherever that is, so it waits only for the question to be there.
  pressAnswer(event) {
    const button = event.target.closest?.(".agk-app-yes");
    if (!button) return;
    const asked = window.agk.askUser(button);
    const name = event.detail === 0 ? "shown" : "still";
    const now = performance.now();
    if (now - asked[name] >= 1000) return;
    asked[name] = now;
    event.preventDefault();
    event.stopImmediatePropagation();
  },

  // Gives the frame of a page the height that it asked for, but not below an open question
  sizePage(entry) {
    if (entry.height && !entry.asking && !entry.isLarge) entry.frame.style.height = `${entry.height}px`;
  },

  sendPage(entry, message) {
    entry.frame.contentWindow?.postMessage({ jsonrpc: "2.0", ...message }, "*");
  },

  hearPage(entry, { id, method, params }) {
    const { page, frame } = entry;
    const send = (message) => window.agk.sendPage(entry, message);
    if (method === "ui/notifications/sandbox-proxy-ready") {
      if (entry.isShown) return;
      entry.isShown = true;
      const html = page.isApp ? page.html : window.agk.dressed(entry);
      const { theme } = window.agk.lookFor(entry);
      send({ method: "ui/notifications/sandbox-resource-ready", params: { html, theme } });
      return window.agk.tellPlace(entry, { state: "open" });
    }
    if (method === "ui/notifications/ag-ui-kit-escape") {
      return window.agk.fillWindow(entry, false);
    }
    if (method === "ui/notifications/sandbox-closed") {
      window.agk.fillWindow(entry, false);
      window.agk.pages.delete(frame.contentWindow);
      frame.remove();
      return window.agk.tellPlace(entry, { state: "closed" });
    }
    if (method === "ui/notifications/size-changed") {
      const height = Number(params?.height);
      if (height > 0) entry.height = Math.min(Math.ceil(height), page.tallest);
      return window.agk.sizePage(entry);
    }
    if (method === "ui/notifications/initialized") {
      if (entry.isReady) return;
      entry.isReady = true;
      if (!page.isApp) return;
      send({ method: "ui/notifications/tool-input", params: { arguments: page.arguments } });
      if (page.hasResult) {
        return send({ method: "ui/notifications/tool-result", params: page.result });
      }
      return entry.ending && send(entry.ending);
    }
    // Any other message without an id wants no answer
    if (typeof id !== "string" && typeof id !== "number") return;
    if (method === "ping") return send({ id, result: {} });
    if (method === "ui/request-display-mode") {
      // The browser counts a click in a frame for the pages around it too. The focus says that
      // the click was in this page and not in the chat.
      const isUsed = navigator.userActivation?.isActive && document.activeElement === frame;
      if (params?.mode === "inline") window.agk.fillWindow(entry, false);
      if (params?.mode === "fullscreen" && isUsed) window.agk.fillWindow(entry, true);
      return send({ id, result: { mode: window.agk.modeOf(entry).displayMode } });
    }
    if (method === "ui/initialize") {
      const csp = { connectDomains: page.connectsTo, resourceDomains: page.loadsFrom };
      const modes = params?.appCapabilities?.availableDisplayModes;
      entry.modes = Array.isArray(modes) ? modes : null;
      window.agk.offerFull(entry);
      const result = {
        protocolVersion: "2026-01-26",
        hostInfo: { name: "ag-ui-kit", version: "1" },
        hostCapabilities: {
          openLinks: {},
          downloadFile: {},
          message: { text: {} },
          ...(page.hasContext ? { updateModelContext: { text: {}, structuredContent: {} } } : {}),
          ...(page.stateLimit ? { viewState: { maxBytes: page.stateLimit } } : {}),
          ...(page.hasTools ? { serverTools: {} } : {}),
          sandbox: { csp, permissions: {} },
        },
        hostContext: {
          ...window.agk.lookFor(entry),
          ...window.agk.modeOf(entry),
          ...(page.stateLimit ? { viewState: page.state } : {}),
          locale: navigator.language,
          timeZone: Intl.DateTimeFormat().resolvedOptions().timeZone,
          platform: "web",
        },
      };
      return send({ id, result });
    }
    const asked = ["tools/call", "ui/open-link", "ui/message", "ui/download-file"];
    if (page.hasContext) asked.push("ui/update-model-context");
    if (page.stateLimit) asked.push("ui/set-view-state");
    if (!asked.includes(method)) {
      return send({ id, error: { code: -32601, message: "The chat does not do this" } });
    }
    if (entry.waiting.size >= 8) {
      return send({ id, error: { code: -32000, message: "Too many requests are open" } });
    }
    if (method === "ui/set-view-state") {
      const size = new TextEncoder().encode(JSON.stringify(params?.state ?? null)).length;
      if (size > page.stateLimit) {
        return send({ id, error: { code: -32602, message: "The state is too large" } });
      }
    }
    const key = (window.agk.requests += 1);
    entry.waiting.set(key, id);
    window.agk.tellPlace(entry, { key, method, params });
  },

  answerPage(place, key, result, error) {
    for (const entry of window.agk.pages.values()) {
      if (entry.place !== place || !entry.waiting.has(key)) continue;
      const id = entry.waiting.get(key);
      entry.waiting.delete(key);
      window.agk.sendPage(entry, error ? { id, error } : { id, result });
    }
  },

  // The colours and fonts of the chat, by the names that MCP Apps gives them
  lookFor({ place }) {
    const style = getComputedStyle(place);
    const names = {
      "--color-background-primary": "surface",
      "--color-background-secondary": "quiet",
      "--color-background-tertiary": "page",
      "--color-text-primary": "text",
      "--color-text-secondary": "muted",
      "--color-text-tertiary": "muted",
      "--color-text-info": "accent",
      "--color-text-success": "success",
      "--color-text-warning": "warning",
      "--color-text-danger": "danger",
      "--color-border-primary": "border",
      "--color-border-secondary": "control",
      "--color-ring-primary": "accent",
      "--font-sans": "sans",
      "--font-mono": "mono",
      "--border-radius-md": "corner-small",
      "--border-radius-lg": "corner",
    };
    const variables = {};
    for (const [name, own] of Object.entries(names)) {
      variables[name] = style.getPropertyValue(`--agk-${own}`).trim();
    }
    return { theme: style.colorScheme === "dark" ? "dark" : "light", styles: { variables } };
  },

  // Gives HTML of the agent the look of the chat, its own height, and links that ask the user
  dressed(entry) {
    const start = () => {
      const root = document.documentElement;
      const tell = (method, params, id) =>
        parent.postMessage({ jsonrpc: "2.0", id, method, params }, "*");
      const wear = ({ theme, styles }) => {
        root.style.colorScheme = theme;
        for (const [key, value] of Object.entries(styles.variables)) {
          root.style.setProperty(key, value);
        }
      };
      addEventListener("message", ({ source, data }) => {
        if (source !== parent || !data?.method?.endsWith("host-context-changed")) return;
        wear(data.params);
      });
      let links = 0;
      addEventListener("click", (event) => {
        const link = event.target.closest?.("a[href]");
        if (!link || !/^https?:/.test(link.href)) return;
        event.preventDefault();
        links += 1;
        tell("ui/open-link", { url: link.href }, links);
      });
      const measure = () =>
        tell("ui/notifications/size-changed", { height: root.getBoundingClientRect().height });
      new ResizeObserver(measure).observe(root);
      tell("ui/notifications/initialized");
      return wear;
    };
    const look = JSON.stringify(window.agk.lookFor(entry)).replaceAll("<", "\\u003c");
    const css =
      "body{margin:0;padding:16px;color:var(--color-text-primary);" +
      "background:var(--color-background-primary);font:15px/1.6 var(--font-sans)}" +
      "a{color:var(--color-text-info)}";
    const html = entry.page.html.replace(/^\s*<!doctype[^>]*>/i, "");
    const script = `<script>(${start})()(${look})<\/script>`;
    return `<!doctype html><meta charset="utf-8"><style>${css}</style>${script}${html}`;
  },

  // Goes to the newest message, which is at 0 in a reversed column. At once, because a slow
  // movement would end where the message was when it started.
  end(area) {
    area.scrollTop = 0;
  },
};
