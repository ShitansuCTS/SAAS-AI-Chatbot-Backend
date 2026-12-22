# Backend Application Architecture

This guide describes what the backend currently does, how its modules connect,
and where data is stored. It documents the current code, not features that are
only mentioned in the roadmap.

## 1. At a glance

This is a single-company AI chatbot backend for Crushaders Tech. It exposes a
FastAPI REST API, stores chat and lead records in PostgreSQL, stores searchable
company knowledge in Qdrant, and uses Groq to generate chat responses.

```text
Next.js UI
    |
    | HTTP requests (JSON or file upload)
    v
FastAPI routes (app/api/routes/)
    |
    +--> Services (RAG, document extraction, chunking)
    |       +--> Groq LLM
    |       +--> FastEmbed embeddings
    |       +--> Qdrant knowledge collection
    |
    +--> PostgreSQL (chat history, leads, lead-form state, source registry)
```

The backend does not train a model. It calls hosted/existing models and retrieves
company information added to its knowledge store.

## 2. Project structure

| Location | Responsibility |
|---|---|
| `app/main.py` | Creates the FastAPI app, configures CORS, initializes PostgreSQL tables at startup, and registers route modules. |
| `app/api/routes/` | HTTP endpoints grouped by feature: shared routes at this level and document, source-catalog, website, and manual Q&A routes under `sources/`. |
| `app/models/chat_models.py` | Pydantic request/response validation models used by the API. |
| `app/models/source_models.py` | Pydantic validation and response models for knowledge sources. |
| `app/api/routes/sources/` | Source-specific HTTP endpoints for document uploads, source listing, website ingestion, and manual Q&A. |
| `app/services/chat/rag_service.py` | Retrieves relevant knowledge, builds a response through the LLM service, and coordinates chat/lead-form state. |
| `app/services/chat/llm_services.py` | Calls Groq for chat answers and lead-intent detection. |
| `app/services/sources/document_ingestion.py` | Extracts text from PDF and TXT uploads. |
| `app/services/sources/qa_ingestion.py` | Formats manual question-and-answer entries and indexes them as knowledge. |
| `app/services/sources/text_chunking.py` | Splits text into overlapping chunks. |
| `app/services/embeddings/embedding_service.py` | Creates document and question embeddings using FastEmbed. |
| `app/services/sources/website_ingestion.py` | Validates public website URLs, crawls bounded same-host HTML pages, and extracts text. |
| `app/vector_db/vector_store.py` | Writes document chunks to and searches the Qdrant collection. |
| `app/memory/chat_memory.py` | Creates and reads/writes PostgreSQL chat, lead, and lead-form tables. |
| `app/memory/knowledge_sources.py` | Creates and manages PostgreSQL source records and ingestion status. |
| `app/memory/database.py` | Opens PostgreSQL connections for the application repositories. |
| `app/config.py` | Contains a required-environment-variable helper; current services mostly read environment variables directly. |

## 3. API routes

The interactive API documentation is available at `http://localhost:8000/api/docs`.
The OpenAPI JSON is at `http://localhost:8000/api/openapi.json`.

| Method and path | Purpose |
|---|---|
| `GET /api/health` | Returns `{"status":"healthy"}`. This is a simple process check, not a check of every dependency. |
| `POST /api/chat` | Retrieves company context, generates a response, stores the conversation, and may signal that the lead form should be shown. |
| `GET /api/leads/status?visitor_id=...` | Checks whether a visitor has already submitted a consented lead. |
| `GET /api/chat/sessions` | Lists chat sessions ordered by most recently active, with pagination and preview fields. |
| `GET /api/chat/sessions/{session_id}` | Returns every saved question-and-answer exchange in one chat session. |
| `POST /api/admin/login` | Compares the submitted password with `ADMIN_PASSWORD`. It does not issue a login token or create a persistent authenticated session. |
| `POST /api/leads` | Validates consent and at least one contact method, then saves or updates a lead. |
| `GET /api/admin/leads` | Lists captured leads in reverse chronological order with pagination. |
| `POST /api/upload-document` | Accepts a PDF or TXT file, extracts and indexes its text, and returns upload information. |
| `GET /api/admin/sources` | Lists registered sources and their status for the frontend. |
| `DELETE /api/admin/sources/{source_id}` | Removes a source's Qdrant chunks and PostgreSQL registry record. |
| `POST /api/admin/sources/websites` | Crawls a bounded number of pages from a public website and indexes their text. |
| `POST /api/admin/sources/qa` | Validates and indexes a manually entered question and answer. |
| `GET /api/admin/company-configuration` | Returns the current company configuration, including its company name and logo URL. |
| `PATCH /api/admin/company-configuration` | Validates and updates one or more company settings in PostgreSQL. |
| `GET /api/widget/configuration` | Public, safe-to-expose widget appearance settings only. |

All eighteen API/widget route operations are registered by `app/main.py`, but each route implementation
lives in its own file under `app/api/routes/`.

The Chats page can request `GET /api/chat/sessions?limit=50&offset=0` to populate
its session list, then call `GET /api/chat/sessions/{session_id}` when a session
is selected. Session summaries include the first question as a title, the latest
question and answer as a preview, message count, and last activity timestamp.
The session-list limit is bounded to 100 records per request.

### Chat request and response

Request:

```json
{
  "question": "What services does the company offer?",
  "session_id": "optional-chat-session-id",
  "visitor_id": "persistent-widget-visitor-id"
}
```

If `session_id` is omitted, the API model generates a UUID. The response includes
that ID; the frontend should keep sending it to continue the same conversation.
The widget stores `visitor_id` separately in local storage and sends it with
chat and lead requests. It creates a fresh `session_id` for a new conversation.
`visitor_id` is optional for backward compatibility with existing API clients;
when supplied, chat access is checked against that visitor's consented lead.

The widget checks `GET /api/leads/status?visitor_id=...` on load. New visitors
see the lead form immediately, and chat input, send, and voice controls remain
disabled until `POST /api/leads` succeeds. Returning visitors with an existing
consented lead skip the form.

Response shape:

```json
{
  "answer": "The assistant's response",
  "session_id": "chat-session-id",
  "show_lead_form": false,
  "suggested_questions": []
}
```

### Lead request

```json
{
  "session_id": "chat-session-id",
  "visitor_id": "persistent-widget-visitor-id",
  "name": "Customer Name",
  "email": "customer@example.com",
  "phone": null,
  "consent": true
}
```

At least one of `email` or `phone` and explicit consent are required.
`visitor_id` is optional for older clients. With a visitor ID, a single lead
record is created or updated for that visitor across separate chat sessions.

### Safe lead-table migration

`initialize_leads_table()` applies an idempotent startup migration that adds a
nullable `visitor_id` column and a partial unique index for non-null visitor IDs.
Existing lead records remain unchanged with `visitor_id = NULL`; no records are
deleted. Those historical rows cannot be associated with a newly generated
browser visitor ID because no visitor identity was recorded previously; such
visitors may need to submit the pre-chat form once after this change. Requests
from older clients continue to use the existing session-based lead behavior.

### Source-list response

`GET /api/admin/sources` returns a JSON array. Each source record includes an
`id`, `name`, `source_type`, `status`, `chunks_stored`, `error_message`,
`pages_crawled`, `pages_failed`, `created_at`, and `updated_at`. The frontend
can use `status` to display whether a source is processing, ready, failed, or
being deleted.

`DELETE /api/admin/sources/{source_id}` works for document, website, and Q&A
sources. It first marks the source as deleting, removes its Qdrant chunks, and
then removes its PostgreSQL registry record. Deletion is rejected while a source
is processing. If Qdrant is unavailable, the source stays marked as deleting so
the frontend can retry the request without exposing its vectors as removed.

Company settings are stored as JSONB in the singleton
`company_configuration` PostgreSQL table. Startup seeds defaults only when
settings are missing and preserves settings already saved. Existing
company-name-only rows are migrated into the JSONB settings field. Chat
generation and lead-intent prompts read the saved company name and agent name
from PostgreSQL, so changing them takes effect without a backend restart.
Fallback text and support contacts are also managed in this configuration.

Example partial update:

```json
{
  "settings": {
    "company_name": "Acme Studio",
    "logo_url": "https://example.com/logo.png",
    "agent_name": "Ava",
    "system_prompt": "Keep answers concise and welcoming.",
    "fallback_message": "I couldn't find that information for {company_name}.",
    "support_email": "help@example.com",
    "support_phone": "+1 555 0100"
  }
}
```

Send only fields being changed. Set `logo_url`, `support_email`, or
`support_phone` to `null` to clear them. The configurable system prompt is
additional company guidance; fixed backend safety and data-handling rules remain
in effect.

Widget presentation settings live under the nested `settings.widget` object and
are partially updated through the same admin configuration API:

```json
{
  "settings": {
    "widget": {
      "primary_color": "#2563EB",
      "position": "right",
      "header_title": "Nova",
      "welcome_message": "Hi! How can I help you today?",
      "input_placeholder": "Type your message...",
      "show_disclaimer": true,
      "show_powered_by": true
    }
  }
}
```

Partial widget updates preserve other widget values. The public
`GET /api/widget/configuration` endpoint returns only the widget object; it does
not expose company prompts or support contact details.

### Embedding the chatbot

The backend serves the standalone JavaScript loader and isolated chat frame:

```html
<script
  chatbot_id="crushaders-main"
  data-type="default"
  src="https://api.testctsl.in/static/widget/chat-widget.js"
></script>
```

The loader derives the API origin from its own script URL and creates a
responsive iframe. The iframe fetches public appearance settings, sends
questions to the existing `POST /api/chat` endpoint. New visitors first see a
separate lead-capture screen and submit through `POST /api/leads`; returning
visitors are checked through `GET /api/leads/status` and enter the chat directly.
The lead screen is not rendered inside the conversation. The single-company
backend currently supports one configuration; `chatbot_id` is accepted for
embed compatibility and does not select a tenant. The embed host must serve
this script over HTTPS in production.

For chat replies, the model returns an answerability flag even when retrieval
returns no context. This allows it to respond briefly to greetings and
pleasantries without inventing company facts. If it cannot answer a factual
question from the provided context, the backend assembles the configured
fallback and optional contact details. The frontend continues to receive the
same `answer` field in the chat response.

## 4. Chat: end-to-end request flow

When the frontend calls `POST /api/chat`:

1. FastAPI validates the JSON using `ChatRequest`.
2. The chat route calls `generate_rag_answer(question, session_id)`.
3. The RAG service loads earlier messages for that session from PostgreSQL.
4. It searches Qdrant for relevant company information:
   - Before the first keyword search in each backend process, the service checks
     for a text index on `page_content` and creates it if missing.
   - Semantic search retrieves up to five chunks using the question embedding.
   - Keyword search checks question words against stored text and can retrieve
     up to ten matching points.
   - The results are combined using Reciprocal Rank Fusion, and up to five
     chunks are assembled as context.
5. The LLM service sends the question, retrieved context, and conversation
   history to Groq. The configured prompt instructs the assistant to answer
   Crushaders Tech questions and not invent unsupported company facts.
6. The RAG service may classify lead intent and maintain its legacy per-session
   lead-capture state. The required pre-chat lead screen is separate and has
   already been completed before a visitor can reach this chat endpoint.
7. The question and answer are saved to PostgreSQL.
8. The route returns the answer, session ID, and suggested questions.

The separate `POST /api/leads` endpoint saves the visitor's details after they
submit the form. It does not automatically extract form details from the chat.

## 5. Document ingestion: end-to-end flow

When the frontend or an admin client calls `POST /api/upload-document`:

1. The request sends a file as `multipart/form-data` using the field name `file`.
2. The route creates a PostgreSQL source record or marks the existing
   same-filename record as `processing`. On a refresh, its last successful
   counts are retained until ingestion finishes.
3. The route reads the file and passes its filename and bytes to the document
    extractor.
4. Only `.pdf` and `.txt` files are supported. The extractor reads PDF page
    text or decodes TXT bytes as UTF-8.
5. Empty extracted text is rejected.
6. The vector-store service splits text into chunks of up to 1,000 characters
   with 200 characters of overlap.
7. FastEmbed creates a vector for each chunk using
   `sentence-transformers/all-MiniLM-L6-v2`.
8. Chunks and metadata are stored in the Qdrant collection
   `company_knowledge`. Each chunk includes the PostgreSQL source ID in addition
   to source, title, source type, and chunk index.
9. After successful indexing, the PostgreSQL record is updated to `ready` with
   the number of stored chunks. If extraction or indexing fails, it is marked
   `failed` with an error message.
10. If the same filename is uploaded again, the existing source record is
    updated and the old Qdrant chunks for that filename are replaced.

The upload response includes the source record, extracted document content,
filename, and number of stored chunks. The original PDF/TXT file itself is not
stored; PostgreSQL holds source metadata and Qdrant holds searchable text
chunks.

## 6. Website ingestion: end-to-end flow

The endpoint is `POST /api/admin/sources/websites`. It accepts a JSON request:

```json
{
  "url": "https://example.com",
  "max_pages": 10
}
```

`max_pages` defaults to 10 and is limited to 20.

1. FastAPI validates the URL and page limit.
2. Before network access, the crawler allows only HTTP/HTTPS on standard ports,
   rejects URL credentials and local/private IP destinations, and checks DNS.
3. PostgreSQL creates a source record or marks the existing same-URL record as
   `processing`, retaining its previous successful counts while the refresh
   runs.
4. The crawler stays on the same host, limits redirects to the same host,
   accepts HTML responses only, caps each page at 2 MiB, and bounds the crawl to
   20 pages and 60 seconds.
5. Each readable page is cleaned and split into chunks. The source ID is added
   to each Qdrant chunk; its page URL is retained as source metadata.
6. After a successful crawl, old Qdrant chunks associated with that source ID
   are deleted, then the refreshed pages are stored. This prevents removed
   pages from remaining searchable after a successful re-crawl.
7. PostgreSQL stores the final status, chunk count, pages crawled, and pages
   that failed to fetch. If no readable pages are found, the source is marked
   `failed`.

The crawl currently runs synchronously in the API request. It is bounded, but
for larger crawls or higher traffic, move it to a durable background job queue
so requests do not wait and jobs can resume after process restarts.

## 7. Models and databases

### Language model (answer generation)

- Provider/client: Groq SDK.
- Model currently specified in code: `openai/gpt-oss-20b`.
- Used for answering chat questions and classifying lead intent.
- This is a remote model call; the backend does not train or fine-tune it.

### Embedding model (search)

- Model: `sentence-transformers/all-MiniLM-L6-v2`, loaded through FastEmbed.
- It converts document chunks and user questions into numerical vectors.
- The model produces 384-dimensional vectors.
- These vectors support semantic search; they are not the generated answer.

### PostgreSQL (application records)

The `psycopg` driver connects to PostgreSQL. At application startup, the backend
creates these tables if they do not already exist:

| Table | Stored data |
|---|---|
| `chat_history` | Session ID, question, answer, and creation time. |
| `leads` | Session ID, name, email/phone, consent, status, and creation time. |
| `lead_capture_state` | Whether the lead form has already been shown for a session. |
| `knowledge_sources` | Source ID, filename/URL, type, ingestion status, chunk/page counts, error message, and timestamps. |

The chat-history table is indexed by session ID and ID. Lead records are
associated with a session; submitting again for that session updates its most
recent lead record.

### Qdrant (searchable knowledge)

Qdrant stores document chunks, their vectors, and source metadata in the
`company_knowledge` collection. It is separate from PostgreSQL: PostgreSQL
stores application records and source status, while Qdrant stores searchable
knowledge. A Qdrant chunk's `source_id` points back to its PostgreSQL source
record.

## 8. Configuration

Set configuration in the backend environment (for local development, a
backend `.env` file is used). Never put backend secrets in the Next.js browser
bundle.

| Variable | Used for |
|---|---|
| `GROQ_API_KEY` | Authenticating Groq calls. |
| `QDRANT_URL` | Qdrant Cloud endpoint. |
| `QDRANT_API_KEY` | Authenticating with Qdrant. |
| `DATABASE_URL` | PostgreSQL connection string; preferred when provided. |
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | PostgreSQL connection settings when `DATABASE_URL` is not set. |
| `ADMIN_PASSWORD` | Admin login password. |

**Code/documentation difference:** the README mentions `GROQ_MODEL`, but the
current LLM service specifies `openai/gpt-oss-20b` directly and does not read
`GROQ_MODEL`. The admin login also has a fallback password of `admin123` if
`ADMIN_PASSWORD` is missing; configure a strong value and replace this fallback
before production use.

## 9. Startup and local testing

From the backend project directory:

```powershell
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The app initializes PostgreSQL tables during startup. If PostgreSQL is
unavailable or its configuration is missing, startup can fail, including for
requests to the health route.

Check health:

```text
GET http://localhost:8000/api/health
```

Try chat from Swagger at `http://localhost:8000/api/docs`, or send JSON to
`POST /api/chat`. For the first request, `session_id` may be omitted; reuse the
returned ID for later messages in the same conversation.

For browser requests, CORS currently allows the configured Vercel frontend
origin and local frontend origins on ports 3000.

## 10. Current scope and things not yet implemented

- The application is configured for one company's knowledge collection; it is
  not multi-tenant and does not isolate multiple companies' data.
- Admin routes, including `GET /api/admin/sources`, are not authenticated yet;
  authentication is deferred. Do not expose them publicly until it is added.
- The admin login only returns a success response; there is no token/session
  authentication protecting the upload or lead endpoints.
- The health endpoint reports a static healthy status. It does not actively
  test Groq or Qdrant availability.
- PostgreSQL initialization is performed in the FastAPI startup handler. It is
  currently a hard dependency for starting the app.
- The Qdrant `page_content` text index is ensured lazily when the first chat
  request performs retrieval, rather than during application startup.
- Website crawling is synchronous and bounded. A durable worker queue is
  preferable for larger crawls or higher production volume.
- URL/DNS validation reduces SSRF risk, but deployments should also block
  private and metadata IP ranges at the network egress/firewall layer to defend
  against DNS rebinding and infrastructure-specific routing.
- Manual question-and-answer sources are not implemented yet.

These are descriptions of current behavior, not recommendations to expose
these endpoints publicly without additional production security and operational
checks.
