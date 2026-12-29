// What the page of a chat does without the server: copying, the button of a
// code block, and links that open in a tab of their own.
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

  // Completes the code blocks and the links of a chat, also after an answer has grown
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
      // In the same tab a link would end the chat. The sanitizer of the browser takes the
      // attribute away, so it cannot come with the text.
      for (const link of area.querySelectorAll(".agk-markdown a[href]:not([target])")) {
        link.target = "_blank";
        link.rel = "noopener noreferrer";
      }
    };
    new MutationObserver(add).observe(area, { childList: true, subtree: true });
    add();
  },

  // Goes to the newest message, which is at 0 in a reversed column. At once, because a slow
  // movement would end where the message was when it started.
  end(area) {
    area.scrollTop = 0;
  },
};
