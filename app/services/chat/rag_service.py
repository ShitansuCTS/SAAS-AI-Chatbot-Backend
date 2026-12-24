"""Retrieve company context and orchestrate chat response generation."""

from threading import Lock

from qdrant_client import models
from app.vector_db.vector_store import get_vector_store # gets the langchain connection to qdrant vector database
from app.services.chat.llm_services import (
    generate_answer,
    generate_fallback_questions,
)
from app.memory.chat_memory import (
    get_chat_history,
    save_chat_message,
)
from app.memory.company_configuration import get_company_configuration
# Minimum similarity score for retrieved chunks.
# We will calibrate this value using actual retrieval tests.
MIN_SEMANTIC_SCORE = 0.15 

_text_index_ready = False
_text_index_lock = Lock()

 
def build_fallback_response(settings: dict) -> str:
    fallback_message = settings.get("fallback_message")
    if not isinstance(fallback_message, str) or not fallback_message.strip():
        raise ValueError("A valid fallback message is not configured.")

    company_name = settings["company_name"] #it stores the company name in the variable company_name
    response = fallback_message.strip().replace(
        "{company_name}",
        company_name,
    )

    # Configured fallback text may contain Markdown from earlier settings.
    import re
    response = re.sub(r"(?m)^[ \t]*[-*][ \t]+", "", response).replace("**", "")

    contact_details = []
    support_email = settings.get("support_email")
    support_phone = settings.get("support_phone")
    if support_email:
        contact_details.append(f"Email: {support_email}")
    if support_phone:
        contact_details.append(f"Phone: {support_phone}")

    if contact_details:
        response += "\n\nYou can contact us:\n" + "\n".join(contact_details)

    return response


def get_knowledge_overview() -> str:
    """Read a small sample of indexed company material for fallback suggestions."""
    from app.vector_db.vector_store import get_qdrant_client, COLLECTION_NAME

    points, _ = get_qdrant_client().scroll(
        collection_name=COLLECTION_NAME,
        limit=12,
        with_payload=True,
        with_vectors=False,
    )
    return "\n\n".join(
        str(point.payload.get("page_content", ""))[:1200]
        for point in points
        if point.payload and point.payload.get("page_content")
    )


def fallback_questions(question, context, history, company_name, suggestions):
    """Keep two distinct suggestions even if the model returns too few."""
    import logging
    import re

    def key(value):
        return re.sub(r"\W+", " ", value.casefold()).strip()

    excluded = {key(question)}
    excluded.update(key(item["question"]) for item in history if item.get("question"))
    result = []

    def add(items):
        for item in items:
            if not isinstance(item, str):
                continue
            item = item.strip()
            normalized = key(item)
            if item.endswith("?") and normalized and normalized not in excluded:
                result.append(item)
                excluded.add(normalized)
            if len(result) == 3:
                break

    if context.strip():
        add(suggestions)

    if len(result) < 2:
        try:
            overview = get_knowledge_overview()
            knowledge = "\n\n".join(part for part in (context, overview) if part.strip())
            if knowledge:
                add(generate_fallback_questions(
                    question, knowledge, history, company_name=company_name
                ))
        except Exception:
            logging.getLogger(__name__).warning(
                "Could not generate fallback suggestions from the knowledge base",
                exc_info=True,
            )

    if len(result) < 2:
        # Use general company questions only when the knowledge base cannot supply enough.
        add([
            f"What does {company_name} do?",
            f"What services does {company_name} offer?",
            f"How can I contact {company_name}?",
            f"Where can I learn more about {company_name}?",
        ])
    if len(result) < 2:
        # Even if every general question appeared earlier, keep two options available.
        for item in (
            f"What does {company_name} do?",
            f"How can I contact {company_name}?",
            f"Where can I learn more about {company_name}?",
        ):
            if key(item) not in {key(value) for value in result}:
                result.append(item)
            if len(result) >= 2:
                break
    return result[:3]



def ensure_text_index():
    global _text_index_ready

    if _text_index_ready:
        return

    with _text_index_lock:
        if _text_index_ready:
            return

        from app.vector_db.vector_store import get_qdrant_client, COLLECTION_NAME

        client = get_qdrant_client() # creates a client instance to interact with the Qdrant database.
        collection = client.get_collection(COLLECTION_NAME) # retrieves the collection information from the Qdrant database.

# Create a text index for the page_content field if it doesn't exist
        if "page_content" not in collection.payload_schema: # 
            client.create_payload_index(
                collection_name=COLLECTION_NAME,
                field_name="page_content",
                field_schema=models.TextIndexParams(
                    type="text",
                    tokenizer=models.TokenizerType.WORD,
                    min_token_len=2,
                    max_token_len=30,
                    lowercase=True
                ),
                wait=True
            )

        _text_index_ready = True

# it receives a question as input and retrieves relevant context from the vector database
# using semantic search, full-text keyword search, and reciprocal rank fusion. 

def retrieve_context(question: str):

    from app.vector_db.vector_store import get_qdrant_client, COLLECTION_NAME

    ensure_text_index()
    vector_store = get_vector_store()
    client = get_qdrant_client()

    # 1. Semantic search
    semantic_results = vector_store.similarity_search_with_score(
        question,
        k=5
    )

    # Filter weak semantic matches
    semantic_results = [
        (document, score)
        for document, score in semantic_results
        if score >= MIN_SEMANTIC_SCORE
    ]

    if not semantic_results:
      return "", []

    # 2. Full-text keyword search
    keyword_results, _ = client.scroll(
        collection_name=COLLECTION_NAME,
        scroll_filter=models.Filter(
            should=[
                models.FieldCondition(
                    key="page_content",
                    match=models.MatchText(text=word)
                )
                for word in question.split()
                if len(word) >= 3
            ]
        ),
        limit=10,
        with_payload=True,
        with_vectors=False
    )

    # 3. Reciprocal Rank Fusion
    rrf_scores = {}
    documents = {}

    for rank, (document, score) in enumerate(semantic_results, 1):
        point_id = document.metadata.get("_id") or document.page_content

        rrf_scores[point_id] = (
            rrf_scores.get(point_id, 0) + 1 / (60 + rank)
        )
        documents[point_id] = document

    for rank, point in enumerate(keyword_results, 1):
        point_id = str(point.id)
        payload = point.payload
        metadata = payload.get("metadata", {})

        from langchain_core.documents import Document

        document = Document(
            page_content=payload.get("page_content", ""),
            metadata=metadata
        )

        rrf_scores[point_id] = (
            rrf_scores.get(point_id, 0) + 1 / (60 + rank)
        )
        documents[point_id] = document

    # 4. Select the best five chunks
    ranked_ids = sorted(
        rrf_scores,
        key=rrf_scores.get,
        reverse=True
    )[:5]

    relevant_chunks = []
    sources = []
    seen_urls = set()

    for point_id in ranked_ids:
        document = documents[point_id]
        title = document.metadata.get("title", "Untitled")
        source = document.metadata.get("source", "")

        relevant_chunks.append(f"""
Source: {title}
Reference: {source}

Content:
{document.page_content}
""")

        # Collect unique website URLs
        if (
            isinstance(source, str)
            and source.startswith(("http://", "https://"))
            and source not in seen_urls
        ):
         sources.append({
        "title": title,
        "url": source
        })  
        seen_urls.add(source)
    return "\n\n".join(relevant_chunks), sources

# here it orchestrates the entire process of generating a response to a user's question, including retrieving context, generating an answer, and saving the conversation.
def generate_rag_answer(question: str, session_id: str):
    settings = get_company_configuration()["settings"]
    company_name = settings["company_name"]
    agent_name = settings["agent_name"]
    system_prompt = settings["system_prompt"]

    # 1. Get previous conversation
    history = get_chat_history(session_id)

    # 2. Retrieve relevant company information
    context, sources = retrieve_context(question)

# 3. Generate the answer and suggested questions
    llm_result = generate_answer(
        question,
        context,
        history,
        company_name=company_name,
        agent_name=agent_name,
        system_prompt=system_prompt,
    )

    # Extract answer and suggested questions
    if isinstance(llm_result, dict):
       answer = llm_result.get("answer")

       suggested_questions = llm_result.get(
        "suggested_questions", []
       )

       if not isinstance(suggested_questions, list):
         suggested_questions = []

       suggested_questions = [
        item.strip()
        for item in suggested_questions
        if isinstance(item, str) and item.strip()
       ][:3]

    else:
      answer = llm_result
      suggested_questions = []
      
    source_url = (
    llm_result.get("source_url", "")
    if isinstance(llm_result, dict)
    else ""
)
    print("LLM SELECTED SOURCE:", source_url)
    print("RETRIEVED SOURCES:", sources)

# Validate that the selected URL was actually retrieved
    if (
     isinstance(source_url, str)
     and source_url.strip()
     and any(item["url"] == source_url.strip() for item in sources)
    ):
     sources = [
        item for item in sources
        if item["url"] == source_url.strip()
    ][:1]
    else:
     sources = []

    # 5. Use fallback if the LLM cannot answer
    if answer is None or not isinstance(answer, str) or not answer.strip():
       answer = build_fallback_response(settings)
       suggested_questions = fallback_questions(
           question, context, history, company_name, suggested_questions
       )
       sources = []

# Do not return retrieved sources for greetings or empty context
    if not context.strip():
        sources = []

    show_lead_form = False

    # 8. Save the conversation
    save_chat_message(session_id, question, answer)

    # 9. Return the response in the existing API format
    return {
    "answer": answer,
    "show_lead_form": show_lead_form,
    "suggested_questions": suggested_questions,
    "sources": sources
}