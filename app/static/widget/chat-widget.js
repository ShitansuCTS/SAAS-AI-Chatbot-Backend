/*!
 * Chat widget loader: floating launcher + animated panel.
 * Embed:
 * <script src="https://YOUR-HOST/static/widget/chat-widget.js"
 *         data-chatbot-id="crushaders-main"
 *         data-widget-path="/widget/frame"  (route that serves chat-widget.html)
 *         data-color="#385c35"              (optional launcher color until config loads)
 *         defer></script>
 */
(function () {
  if (window.__chatWidgetLoaded) return;
  window.__chatWidgetLoaded = true;

  var script = document.currentScript;
  var data = (script && script.dataset) || {};
  var host = new URL(script.src).origin;
  var chatbotId = data.chatbotId || "crushaders-main";
  var path = data.widgetPath || "/widget/frame";
  var color = data.color || "#385c35";
  var position = data.position === "left" ? "left" : "right";
  var open = false;

  var css = [
    ".cw-root{--cw-color:" + color + ";position:fixed;right:24px;bottom:24px;z-index:2147483000;font-family:system-ui,sans-serif;visibility:hidden}",
    ".cw-root.cw-left{left:24px;right:auto}",
    ".cw-launcher{position:relative;display:grid;place-items:center;width:50px;height:50px;padding:0;border:0;border-radius:50%;",
    "background:var(--cw-color);color:#fff;cursor:pointer;box-shadow:0 6px 20px rgba(15,23,42,.28);",
    "transition:transform .25s cubic-bezier(.22,1,.36,1),box-shadow .25s,opacity .25s}",
    ".cw-launcher:active{transform:scale(.94)}",
    ".cw-launcher:focus-visible{outline:3px solid #fff;outline-offset:-6px}",
    ".cw-launcher svg{position:absolute;width:26px;height:26px;transition:transform .4s cubic-bezier(.22,1,.36,1),opacity .25s}",
    ".cw-launcher.cw-has-logo{background:#fff}",
    ".cw-launcher.cw-has-logo .cw-icon-chat{display:none}",
    ".cw-open .cw-launcher.cw-has-logo{background:var(--cw-color)}",
    ".cw-launcher-logo{width:100%;height:100%;padding:4px;border-radius:50%;object-fit:contain;background:#fff}",
    ".cw-open .cw-launcher-logo{opacity:0;transform:rotate(-90deg) scale(.5)}",
    ".cw-icon-close{opacity:0;transform:rotate(-90deg) scale(.5)}",
    ".cw-open .cw-icon-chat{opacity:0;transform:rotate(90deg) scale(.5)}",
    ".cw-open .cw-icon-close{opacity:1;transform:none}",
    ".cw-panel{position:absolute;right:0;bottom:76px;width:400px;height:min(660px,calc(100vh - 124px));height:min(660px,calc(100dvh - 124px));",
    "border-radius:5px;overflow:hidden;box-shadow:0 12px 40px rgba(15,23,42,.22),0 0 0 1px rgba(15,23,42,.06);",
    "transform-origin:bottom right;opacity:0;visibility:hidden;pointer-events:none;transform:translateY(18px) scale(.92);",
    "transition:transform .38s cubic-bezier(.22,1,.36,1),opacity .25s ease,visibility 0s linear .38s}",
    ".cw-root.cw-left .cw-panel{right:auto;left:0;transform-origin:bottom left}",
    ".cw-open .cw-panel{opacity:1;visibility:visible;pointer-events:auto;transform:none;transition-delay:0s}",
    ".cw-panel iframe{display:block;width:100%;height:100%;border:0;background:transparent}",
    "@media (max-width:480px){",
    ".cw-root{right:16px;bottom:16px}",
    ".cw-root.cw-left{left:16px;right:auto}",
    ".cw-panel{position:fixed;inset:0;width:100%;height:100vh;height:100dvh;border-radius:0;bottom:0;transform-origin:bottom center;transform:translateY(40px)}",
    ".cw-open .cw-launcher{opacity:0;pointer-events:none;transform:scale(.6)}",
    "}",
    "@media (prefers-reduced-motion:reduce){.cw-root *{transition-duration:.01ms!important}}",


    ".cw-greeting{position:absolute;right:0;left:auto;bottom:64px;width:max-content;max-width:min(320px,calc(100vw - 32px));box-sizing:border-box;overflow-wrap:anywhere;display:flex;align-items:center;gap:10px;padding:12px 14px;background:#fff;color:#1f2937;border-radius:5px;box-shadow:0 5px 24px rgba(15,23,42,.16);font-size:13px;line-height:1.5;font-weight:500;opacity:0;visibility:hidden;transform:translateY(10px) scale(.96);transform-origin:bottom right;transition:opacity .3s ease,transform .3s ease,visibility .3s;z-index:2}",
    ".cw-root.cw-left .cw-greeting{left:0;right:auto;transform-origin:bottom left}",

    ".cw-greeting.cw-greeting-visible{opacity:1;visibility:visible;transform:translateY(0) scale(1)}",
    ".cw-greeting-text{flex:1}",
    ".cw-greeting-close{flex-shrink:0;width:22px;height:22px;border:0;border-radius:50%;background:#f1f5f9;color:#64748b;font-size:16px;line-height:1;cursor:pointer;display:grid;place-items:center}",
    ".cw-greeting-close:hover{background:#e2e8f0;color:#1e293b}",
    ".cw-open .cw-greeting{opacity:0;visibility:hidden;pointer-events:none;transform:translateY(8px)}",
    "@media(max-width:480px){.cw-greeting{max-width:calc(100vw - 32px);font-size:12px;padding:10px 12px}}",

  ].join("");

  var style = document.createElement("style");
  style.textContent = css;
  document.head.appendChild(style);

  var root = document.createElement("div");
  root.className = "cw-root" + (position === "left" ? " cw-left" : "");

  root.innerHTML =
    '<div class="cw-greeting" role="status" aria-live="polite">' +
    '<span class="cw-greeting-text">Hi, I am Nova! How can I help you today?</span>' +
    '<button class="cw-greeting-close" type="button" aria-label="Dismiss greeting">&times;</button>' +
    '</div>' +
    '<div class="cw-panel" id="cw-panel" role="dialog" aria-label="Chat" aria-hidden="true"></div>' +
    '<button class="cw-launcher" type="button" aria-label="Open chat" aria-expanded="false" aria-controls="cw-panel">' +
    '<svg class="cw-icon-chat" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12Z"/></svg>' +
    '<svg class="cw-icon-close" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg>' +
    "</button>";

  document.body.appendChild(root);


  var panel = root.querySelector(".cw-panel");
  var launcher = root.querySelector(".cw-launcher");
  var greeting = root.querySelector(".cw-greeting");
  var greetingText = root.querySelector(".cw-greeting-text");
  var greetingClose = root.querySelector(".cw-greeting-close");
  var launcherLogo = null;

  var greetingDismissed = false;


  var greetingTimer = null;

  function showGreeting() {
    if (greetingDismissed || open) return;

    window.clearTimeout(greetingTimer);

    greetingTimer = window.setTimeout(function () {
      if (!greetingDismissed && !open) {
        greeting.classList.add("cw-greeting-visible");
      }
    }, 800);
  }

  function hideGreeting() {
    window.clearTimeout(greetingTimer);
    greeting.classList.remove("cw-greeting-visible");
  }


  function hideGreeting() {
    greeting.classList.remove("cw-greeting-visible");
  }


  greetingClose.addEventListener("click", function () {
    greetingDismissed = true;
    hideGreeting();
  });



  function setWidgetPosition(value) {
    var left = value === "left";
    var offset = window.matchMedia("(max-width:480px)").matches ? "16px" : "24px";
    root.classList.toggle("cw-left", left);
    root.style.setProperty("left", left ? offset : "auto", "important");
    root.style.setProperty("right", left ? "auto" : offset, "important");
  }

  function showLauncher() {
    root.style.visibility = "visible";
    showGreeting();
  }

  setWidgetPosition(position);
  window.addEventListener("resize", function () {
    setWidgetPosition(root.classList.contains("cw-left") ? "left" : "right");
  });

  function setLauncherLogo(url) {
    if (launcherLogo) launcherLogo.remove();
    launcherLogo = null;
    launcher.classList.remove("cw-has-logo");
    if (typeof url !== "string" || !url.trim()) {
      showLauncher();
      return;
    }

    var image = document.createElement("img");
    image.className = "cw-launcher-logo";
    image.alt = "";
    image.referrerPolicy = "no-referrer";
    var logoLoadTimeout = window.setTimeout(function () {
      if (launcherLogo === image) {
        image.remove();
        launcherLogo = null;
        launcher.classList.remove("cw-has-logo");
        showLauncher();
      }
    }, 3000);
    image.onerror = function () {
      window.clearTimeout(logoLoadTimeout);
      image.remove();
      launcherLogo = null;
      launcher.classList.remove("cw-has-logo");
      showLauncher();
    };
    image.onload = function () {
      window.clearTimeout(logoLoadTimeout);
      showLauncher();
    };
    image.src = url;
    launcherLogo = image;
    launcher.classList.add("cw-has-logo");
    launcher.appendChild(image);
  }

  var iframe = document.createElement("iframe");
  iframe.title = "Chat widget";
  iframe.setAttribute("allow", "microphone");
  iframe.src = host + path + "?chatbot_id=" + encodeURIComponent(chatbotId) +
    "&parent_origin=" + encodeURIComponent(location.origin);
  panel.appendChild(iframe);

  function setOpen(value) {
    open = value;
    root.classList.toggle("cw-open", open);
    launcher.setAttribute("aria-expanded", String(open));
    launcher.setAttribute("aria-label", open ? "Close chat" : "Open chat");
    panel.setAttribute("aria-hidden", String(!open));
    if (open) {
      hideGreeting();
      try { iframe.contentWindow.focus(); } catch (e) { }
    } else {
      launcher.focus({ preventScroll: true });
    }
  }

  launcher.addEventListener("click", function () { setOpen(!open); });

  window.addEventListener("message", function (event) {
    if (event.origin !== host || event.source !== iframe.contentWindow) return;

    var msg = event.data || {};

    if (msg.type === "company-chat-widget-config" && msg.widget) {
      if (typeof msg.widget.primary_color === "string") {
        root.style.setProperty("--cw-color", msg.widget.primary_color);
      }
      if (typeof msg.widget.agent_name === "string" && msg.widget.agent_name.trim()) {
        greetingText.textContent =
          "👋 Hi!, I am " + msg.widget.agent_name.trim() +
          "! How can I help you today?";
      }
      setWidgetPosition(msg.widget.position === "left" ? "left" : "right");

      setLauncherLogo(msg.widget.logo_url);

    } else if (msg.type === "company-chat-widget-close") {
      setOpen(false);
    }
  });

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && open) setOpen(false);
  });

  window.ChatWidget = { open: function () { setOpen(true); }, close: function () { setOpen(false); }, toggle: function () { setOpen(!open); } };
})();