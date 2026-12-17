"""Retrieve company context and orchestrate chat response generation."""

from threading import Lock

from qdrant_client import models
from app.vector_db.vector_store import get_vector_store # gets the langchain connection to qdrant vector database
from app.services.chat.llm_services import (
    generate_answer,
)
from app.memory.chat_memory import (
    get_chat_history,
    save_chat_message,
    get_lead_capture_status,
    mark_lead_form_shown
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

    contact_details = []
    support_email = settings.get("support_email")
    support_phone = settings.get("support_phone")
    if support_email:
        contact_details.append(f"- **Email:** {support_email}")
    if support_phone:
        contact_details.append(f"- **Phone:** {support_phone}")

    if contact_details:
        response += "\n\nYou can contact us:\n" + "\n".join(contact_details)

    return response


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

    print("\n" + "=" * 65)
    print("                    NOVA - RAG RETRIEVAL")
    print("=" * 65)
    print(f"Question: {question}")

    # 1. Semantic search
    semantic_results = vector_store.similarity_search_with_score(
        question,
        k=5
    )

    print("\n[1] SEMANTIC SEARCH (Cosine Similarity)")
    print("-" * 65)
    print(f"{'Rank':<7}{'Cosine Score':<18}{'Chunk':<10}Page Title")
    print("-" * 65)

    for rank, (document, score) in enumerate(semantic_results, 1):
        title = document.metadata.get("title", "Untitled")
        chunk = document.metadata.get("chunk_index", "-")
        status = "Accepted" if score >= MIN_SEMANTIC_SCORE else "Filtered"

        print(
            f"{rank:<7}{score:<18.6f}{str(chunk):<10}"
            f"{title[:35]} ({status})"
        )

    # Filter weak semantic matches
    semantic_results = [
        (document, score)
        for document, score in semantic_results
        if score >= MIN_SEMANTIC_SCORE
    ]

    print("-" * 65)
    print(f"Accepted semantic results: {len(semantic_results)} / 5")

    if not semantic_results:
        print("[RAG] No semantic results found.")
        print("=" * 65)
        return ""

    best_score = semantic_results[0][1]
    print(f"Best semantic similarity: {best_score:.6f}")

    if best_score < MIN_SEMANTIC_SCORE:
        print("[RAG] Relevance too low. Rejecting retrieved context.")
        print("=" * 65)
        return ""

    if not semantic_results:
        print("[RAG] Skipping keyword search because semantic relevance is too low.")
        print("=" * 65)
        return ""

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

    print("\n[2] KEYWORD SEARCH")
    print("-" * 65)
    print(f"{'Rank':<7}{'Chunk':<10}Page Title")
    print("-" * 65)

    for rank, point in enumerate(keyword_results, 1):
        metadata = point.payload.get("metadata", {})
        title = metadata.get("title", "Untitled")
        chunk = metadata.get("chunk_index", "-")

        print(f"{rank:<7}{str(chunk):<10}{title[:45]}")

    print("-" * 65)
    print(f"Keyword results: {len(keyword_results)}")

    # 3. Reciprocal Rank Fusion
    rrf_scores = {}
    documents = {}

    for rank, (document, score) in enumerate(semantic_results, 1):
        point_id = document.metadata.get("_id") or document.page_content

        rrf_scores[point_id] = (
            rrf_scores.get(point_id, 0) + 1 / (60 + rank)
        )
        documents[point_id] = document

    semantic_ids = {
        document.metadata.get("_id")
        for document, score in semantic_results
    }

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

    print("\n[3] FINAL RRF RANKING")
    print("-" * 65)
    print(f"{'Rank':<7}{'RRF Score':<18}{'Chunk':<10}Page Title")
    print("-" * 65)

    relevant_chunks = []

    for rank, point_id in enumerate(ranked_ids, 1):
        document = documents[point_id]
        score = rrf_scores[point_id]

        title = document.metadata.get("title", "Untitled")
        chunk = document.metadata.get("chunk_index", "-")

        print(
            f"{rank:<7}{score:<18.8f}{str(chunk):<10}"
            f"{title[:35]}"
        )

        source = document.metadata.get("source", "Unknown source")

        relevant_chunks.append(f"""
Source: {title}
Reference: {source}

Content:
{document.page_content}
""")

    print("-" * 65)
    print(
        f"SUMMARY: Semantic={len(semantic_results)} | "
        f"Keyword={len(keyword_results)} | "
        f"Final={len(ranked_ids)}"
    )
    print("=" * 65 + "\n")

    return "\n\n".join(relevant_chunks)

# here it orchestrates the entire process of generating a response to a user's question, including retrieving context, generating an answer, detecting lead intent, and saving the conversation.
def generate_rag_answer(question: str, session_id: str):
    settings = get_company_configuration()["settings"]
    company_name = settings["company_name"]
    agent_name = settings["agent_name"]
    system_prompt = settings["system_prompt"]

    # 1. Get previous conversation
    history = get_chat_history(session_id)

    # 2. Retrieve relevant company information
    context = retrieve_context(question)

    # 4. Generate answer AND detect lead intent in one Groq call
    llm_result = generate_answer(
        question,
        context,
        history,
        company_name=company_name,
        agent_name=agent_name,
        system_prompt=system_prompt,
    )

    # Extract the answer and lead classification
    # Because now we need to receive two results from one LLM call instead of making separate calls.
    if isinstance(llm_result, dict):
        answer = llm_result.get("answer")

        is_potential_lead = (
            llm_result.get("is_potential_lead") is True
        )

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
        is_potential_lead = False
        suggested_questions = []

    # 5. Use fallback if the LLM cannot answer
    if answer is None or not isinstance(answer, str) or not answer.strip():
      answer = build_fallback_response(settings)
      suggested_questions = []

    # 4. Check whether the lead form was already shown
    lead_status = get_lead_capture_status(session_id)

    show_lead_form = False #lead form should not displayed here by default

    # 7. Show the lead form only when appropriate
    print("LLM lead intent:", is_potential_lead)
    print("Lead form status:", lead_status)
    
    if lead_status == "not_shown" and is_potential_lead:

        show_lead_form = True

        mark_lead_form_shown(session_id)
        
    print("DEBUG - Final show_lead_form:", show_lead_form)

    # 8. Save the conversation
    save_chat_message(session_id, question, answer)

    # 9. Return the response in the existing API format
    return {
    "answer": answer,
    "show_lead_form": show_lead_form,
    "suggested_questions": suggested_questions
}