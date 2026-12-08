(function () {
    "use strict";

    const apiBase = window.location.origin;
    const messages = document.getElementById("messages");
    const form = document.getElementById("chatForm");
    const input = document.getElementById("question");
    const headerTitle = document.getElementById("headerTitle");
    const leadSlot = document.getElementById("leadSlot");
    const chatError = document.getElementById("chatError");
    const disclaimer = document.getElementById("disclaimer");
    const poweredBy = document.getElementById("poweredBy");
    const defaults = {
        primary_color: "#2563EB",
        position: "right",
        header_title: "Nova",
        welcome_message: "Hi! How can I help you today?",
        input_placeholder: "Type your message...",
        show_disclaimer: true,
        show_powered_by: true,
    };

    let sessionId;
    let leadFormShown = false;

    function showError(message) {
        chatError.textContent = message;
        chatError.hidden = false;
    }

    function addMessage(text, type) {
        const message = document.createElement("div");
        message.className = `message ${type}`;
        message.textContent = text;
        messages.appendChild(message);
        messages.scrollTop = messages.scrollHeight;
        return message;
    }

    function applyConfiguration(widget) {
        const color = /^#(?:[0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})$/i.test(
            widget.primary_color,
        )
            ? widget.primary_color
            : defaults.primary_color;

        document.documentElement.style.setProperty("--primary", color);
        headerTitle.textContent = widget.header_title;
        input.placeholder = widget.input_placeholder;
        disclaimer.hidden = !widget.show_disclaimer;
        poweredBy.hidden = !widget.show_powered_by;

        const parentOrigin = new URLSearchParams(window.location.search)
            .get("parent_origin");
        if (parentOrigin) {
            try {
                const parsedOrigin = new URL(parentOrigin);
                if (["http:", "https:"].includes(parsedOrigin.protocol)) {
                    window.parent.postMessage(
                        {
                            type: "company-chat-widget-config",
                            widget: {
                                primary_color: color,
                                position: widget.position,
                                header_title: widget.header_title,
                            },
                        },
                        parsedOrigin.origin,
                    );
                }
            } catch (error) {
                console.warn("Invalid embed parent origin.", error);
            }
        }

        addMessage(widget.welcome_message, "bot");
    }

    function createLeadForm() {
        if (leadFormShown) return;
        leadFormShown = true;

        const formElement = document.createElement("form");
        formElement.className = "lead-form";
        formElement.innerHTML = `
            <p>Would you like our team to contact you? Share your details below.</p>
            <label class="sr-only" for="leadName">Your name</label>
            <input id="leadName" name="name" type="text" maxlength="255" placeholder="Your name" required>
            <label class="sr-only" for="leadEmail">Email address (optional)</label>
            <input id="leadEmail" name="email" type="email" maxlength="254" placeholder="Email address (optional)">
            <label class="sr-only" for="leadPhone">Phone number (optional)</label>
            <input id="leadPhone" name="phone" type="tel" maxlength="50" placeholder="Phone number (optional)">
            <label class="lead-consent">
                <input name="consent" type="checkbox" required>
                <span>I agree to be contacted about my enquiry.</span>
            </label>
            <button type="submit">Send my details</button>
        `;

        formElement.addEventListener("submit", async function (event) {
            event.preventDefault();
            const submitButton = formElement.querySelector("button");
            const formData = new FormData(formElement);
            const email = String(formData.get("email") || "").trim();
            const phone = String(formData.get("phone") || "").trim();
            if (!email && !phone) {
                showError("Please provide an email address or phone number.");
                return;
            }

            submitButton.disabled = true;
            chatError.hidden = true;
            try {
                const response = await fetch(`${apiBase}/api/leads`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        session_id: sessionId,
                        name: String(formData.get("name") || "").trim(),
                        email: email || null,
                        phone: phone || null,
                        consent: formData.get("consent") === "on",
                    }),
                });
                const data = await response.json();
                if (!response.ok) {
                    throw new Error(
                        data.detail || "Unable to submit your details.",
                    );
                }

                formElement.remove();
                addMessage(
                    "Thank you. Your details have been submitted.",
                    "bot",
                );
            } catch (error) {
                showError(
                    error instanceof Error
                        ? error.message
                        : "Unable to submit your details.",
                );
                submitButton.disabled = false;
            }
        });

        leadSlot.replaceChildren(formElement);
        leadSlot.scrollIntoView({ block: "nearest" });
    }

    async function loadConfiguration() {
        const response = await fetch(`${apiBase}/api/widget/configuration`, {
            headers: { Accept: "application/json" },
        });
        if (!response.ok) {
            throw new Error("Unable to load chatbot appearance settings.");
        }
        const data = await response.json();
        return { ...defaults, ...(data.widget || {}) };
    }

    form.addEventListener("submit", async function (event) {
        event.preventDefault();
        const question = input.value.trim();
        if (!question) return;

        chatError.hidden = true;
        addMessage(question, "user");
        input.value = "";
        input.disabled = true;
        form.querySelector("button").disabled = true;

        try {
            const requestBody = { question };
            if (sessionId) requestBody.session_id = sessionId;

            const response = await fetch(`${apiBase}/api/chat`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(requestBody),
            });
            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.detail || "Chat request failed.");
            }

            sessionId = data.session_id;
            addMessage(data.answer, "bot");
            if (data.show_lead_form) createLeadForm();
        } catch (error) {
            showError(
                error instanceof Error
                    ? error.message
                    : "Sorry, something went wrong. Please try again.",
            );
        } finally {
            input.disabled = false;
            form.querySelector("button").disabled = false;
            input.focus();
        }
    });

    loadConfiguration()
        .then(applyConfiguration)
        .catch(function (error) {
            console.error("Could not initialize the company chat widget.", error);
            applyConfiguration(defaults);
            showError(
                "Chat appearance settings could not be loaded. Default appearance is shown.",
            );
        });
})();
