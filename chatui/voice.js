// Voice view: only the orb, the sky and subtitles. F2 flips to the full chat and back.
(() => {
  const app = document.getElementById("app");
  const subs = document.getElementById("subs");
  let hideTimer = 0, fallback = 0;

  function say(text, who) {
    clearTimeout(hideTimer); clearTimeout(fallback);
    subs.textContent = (text || "").replace(/[*_`#>]+/g, "").trim();
    subs.dataset.who = who;
  }
  const clearSoon = (ms) => { clearTimeout(hideTimer); hideTimer = setTimeout(() => (subs.textContent = ""), ms); };

  const inner = HC.recv.bind(HC);
  HC.recv = (msg) => {
    inner(msg);
    if (msg.t === "caption") say(msg.text, "morph");                 // the sentence he is saying right now
    else if (msg.t === "add" && msg.msg.role === "user") say(msg.msg.text, "you");
    else if (msg.t === "add" && msg.msg.role === "assistant") {
      clearTimeout(fallback);                                         // if no captions follow, show the reply
      fallback = setTimeout(() => { say(msg.msg.text, "morph"); clearSoon(9000); }, 600);
    } else if (msg.t === "speaking" && !msg.on) clearSoon(4000);
  };

  window.addEventListener("keydown", (e) => {
    if (e.key === "F2") { e.preventDefault(); app.classList.toggle("voice"); }
  });
})();
