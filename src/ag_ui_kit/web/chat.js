// What the page of a chat does without the server: copying, the button of a code block, and speech.
window.agk ??= {
  async copy(text) {
    try {
      await navigator.clipboard.writeText(text);
      return;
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
    document.execCommand("copy");
    box.remove();
  },

  // Copies for a button, which says for two seconds that it did
  async press(event, text, copiedLabel) {
    const button = event.currentTarget;
    const sign = button.querySelector("i");
    const before = [button.ariaLabel, sign.textContent];
    if (before[0] === copiedLabel) return;
    const show = (label, icon) => {
      button.ariaLabel = button.title = label;
      sign.textContent = icon;
    };
    await window.agk.copy(text);
    show(copiedLabel, "check");
    setTimeout(() => show(...before), 2000);
  },

  // Gives each code block of a chat a copy button, also after an answer has grown
  watch(area, copyLabel, copiedLabel) {
    const add = () => {
      const blocks = area.querySelectorAll(".agk-markdown .codehilite:not(:has(> .agk-copy))");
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
    };
    new MutationObserver(add).observe(area, { childList: true, subtree: true });
    add();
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

  // Records what the user says, until a second press, the time limit or Escape, which discards
  // it. Each change of the state goes to `line` as an event.
  recording: null,
  async record(button, line, loader, seconds) {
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
    recorder = new MediaRecorder(stream, { mimeType, audioBitsPerSecond: 32000 });
    const pieces = [];
    recorder.ondataavailable = (event) => pieces.push(event.data);
    recorder.onstop = () => {
      clear();
      if (!isKept) return say("idle");
      const type = recorder.mimeType.split(";")[0];
      say("sending");
      runMethod(loader, "addFiles", [[new File(pieces, "recording", { type })]]);
    };
    recorder.start();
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

  // Goes to the newest message, which is at 0 in a reversed column. At once, because a slow
  // movement would end where the message was when it started.
  end(area) {
    area.scrollTop = 0;
  },
};
