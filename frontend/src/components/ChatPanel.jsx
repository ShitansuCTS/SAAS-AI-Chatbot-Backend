
import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { sendChat, submitLead } from "../api.js";

const GREETING =
  "Hi there! 👋 I'm Nova, your AI assistant. I can answer questions about the company, its services, documents, and more. How can I help you today?";

const SUGGESTIONS = [
  "What services does the company offer?",
  "Tell me about the company",
  "How can I get in touch?",
  "What technologies do you use?",
];

function NovaAvatar() {
  return (
    <div className="nova-avatar" title="Nova">
      🤖
    </div>
  );
}

function LeadEnquiryCard({ sessionId }) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [consent, setConsent] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [success, setSuccess] = useState("");
  const [error, setError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSuccess("");

    if (!name.trim()) {
      setError("Please enter your name.");
      return;
    }

    if (!email.trim() && !phone.trim()) {
      setError("Please provide either your email address or phone number.");
      return;
    }

    if (!consent) {
      setError("Please provide your consent before submitting.");
      return;
    }

    setSubmitting(true);

    try {
      const result = await submitLead({
        session_id: sessionId,
        name: name.trim(),
        email: email.trim() || null,
        phone: phone.trim() || null,
        consent,
      });

      setSuccess(
        result.message || "Your enquiry has been submitted successfully."
      );
    } catch (err) {
      setError(err.message || "Unable to submit your enquiry. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="lead-card">
      {success ? (
        <>
          <h3>Thank you!</h3>
          <p className="lead-success">{success}</p>
        </>
      ) : (
        <>
          <h3>Let's connect! 👋</h3>
          <p>
            Share your contact details so our team can get in touch with you.
            You can also continue chatting with Nova without submitting.
          </p>

          <form className="lead-form" onSubmit={handleSubmit}>
            <label>
              Your name *
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Enter your name"
                required
              />
            </label>

            <label>
              Email address
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="Enter your email"
              />
            </label>

            <label>
              Phone number
              <input
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="Enter your phone number"
              />
            </label>

            <label className="lead-consent">
              <input
                type="checkbox"
                checked={consent}
                onChange={(e) => setConsent(e.target.checked)}
              />
              I agree to be contacted by Crushaders Tech regarding my enquiry.
            </label>

            {error && <p className="lead-error">{error}</p>}

            <button className="btn" type="submit" disabled={submitting}>
              {submitting ? "Submitting..." : "Submit Enquiry"}
            </button>
          </form>
        </>
      )}
    </div>
  );
}


function ChatPanel() {
  const [messages, setMessages] = useState([
    { role: "assistant", text: GREETING },
  ]);
  const [showSuggestions, setShowSuggestions] = useState(true);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [sessionId] = useState(() => crypto.randomUUID());
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function submit(text) {
    const question = text.trim();
    if (!question || loading) return;

    setShowSuggestions(false);
    setMessages((prev) => [...prev, { role: "user", text: question }]);
    setInput("");
    setLoading(true);

    try {
      const data = await sendChat(question, sessionId);
      console.log("Nova API response:", data);
      console.log("Lead form flag:", data.show_lead_form);

      setMessages((prev) => [
        ...prev,
        { role: "assistant", text: data.answer },
        ...(data.show_lead_form ? [{ role: "lead-form" }] : []),
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: "error", text: err.message },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submit(input);
    }
  }

  return (
    <section className="panel chat">
      <div className="messages">
        {messages.map((m, i) =>
          m.role === "lead-form" ? (
            <LeadEnquiryCard key={i} sessionId={sessionId} />
          ) : (
            <div key={i} className={`message-row ${m.role}-row`}>
              {m.role === "assistant" && <NovaAvatar />}

              <div className={`bubble ${m.role}`}>
                {m.role === "assistant" ? (
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>
                    {m.text}
                  </ReactMarkdown>
                ) : (
                  m.text
                )}
              </div>
            </div>
          )
        )}

        {showSuggestions && (
          <div className="suggestions">
            <p className="suggestions-label">Try asking:</p>
            <div className="chips">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  className="chip"
                  onClick={() => submit(s)}
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {loading && (
          <div className="message-row assistant-row">
            <NovaAvatar />
            <div className="bubble assistant typing">
              <span></span>
              <span></span>
              <span></span>
            </div>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      <div className="composer">
        <textarea
          rows={1}
          value={input}
          placeholder="Message Nova..."
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
        />

        <button
          className="btn"
          onClick={() => submit(input)}
          disabled={loading || !input.trim()}
        >
          Send
        </button>
      </div>
    </section>
  );
}

export default ChatPanel;
