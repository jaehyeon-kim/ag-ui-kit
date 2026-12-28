// What the page of a chat does without the server: copying, and the button of a code block.
window.agk ??= {
  async copy(text) {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return;
    }
    // A page over http:// has no clipboard, so the text is copied from a hidden box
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

  // Goes to the newest message, which is at 0 in a reversed column
  end(area) {
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    area.scrollTo({ top: 0, behavior: still ? "auto" : "smooth" });
  },
};
