# """Retrieve company context and orchestrate chat response generation."""

# from threading import Lock

# from qdrant_client import models
# from app.vector_db.vector_store import get_vector_store
# from app.services.chat.llm_services import (
#     generate_answer,
#     detect_lead_intent
# )
# from app.memory.chat_memory import (
#     get_chat_history,
#     save_chat_message,
#     get_lead_capture_status,
#     mark_lead_form_shown
# )
# from app.memory.company_configuration import get_company_configuration
# # Minimum similarity score for retrieved chunks.
# # We will calibrate this value using actual retrieval tests.

# _text_index_ready = False
# _text_index_lock = Lock()


# def build_fallback_response(settings: dict) -> str:
#     fallback_message = settings.get("fallback_message")
#     if not isinstance(fallback_message, str) or not fallback_message.strip():
#         raise ValueError("A valid fallback message is not configured.")

#     company_name = settings["company_name"]
#     response = fallback_message.strip().replace(
#         "{company_name}",
#         company_name,
#     )

#     contact_details = []
#     support_email = settings.get("support_email")
#     support_phone = settings.get("support_phone")
#     if support_email:
#         contact_details.append(f"- **Email:** {support_email}")
#     if support_phone:
#         contact_details.append(f"- **Phone:** {support_phone}")

#     if contact_details:
#         response += "\n\nYou can contact us:\n" + "\n".join(contact_details)

#     return response


# def ensure_text_index():
#     global _text_index_ready

#     if _text_index_ready:
#         return

#     with _text_index_lock:
#         if _text_index_ready:
#             return

#         from app.vector_db.vector_store import get_qdrant_client, COLLECTION_NAME

#         client = get_qdrant_client()
#         collection = client.get_collection(COLLECTION_NAME)

#         if "page_content" not in collection.payload_schema:
#             client.create_payload_index(
#                 collection_name=COLLECTION_NAME,
#                 field_name="page_content",
#                 field_schema=models.TextIndexParams(
#                     type="text",
#                     tokenizer=models.TokenizerType.WORD,
#                     min_token_len=2,
#                     max_token_len=30,
#                     lowercase=True
#                 ),
#                 wait=True
#             )

#         _text_index_ready = True


# def retrieve_context(question: str):

#     from app.vector_db.vector_store import get_qdrant_client, COLLECTION_NAME

#     ensure_text_index()
#     vector_store = get_vector_store()
#     client = get_qdrant_client()

#     # 1. Semantic search
#     semantic_results = vector_store.similarity_search_with_score(
#         question,
#         k=5
#     )

#     # 2. Full-text keyword search
#     keyword_results, _ = client.scroll(
#         collection_name=COLLECTION_NAME,
#         scroll_filter=models.Filter(
#             should=[
#                 models.FieldCondition(
#                     key="page_content",
#                     match=models.MatchText(text=word)
#                 )
#                 for word in question.split()
#                 if len(word) >= 3
#             ]
#         ),
#         limit=10,
#         with_payload=True,
#         with_vectors=False
#     )

#     # 3. Reciprocal Rank Fusion
#     rrf_scores = {}
#     documents = {}

#     for rank, (document, score) in enumerate(semantic_results, 1):

#         point_id = document.metadata.get("_id") or document.page_content

#         rrf_scores[point_id] = rrf_scores.get(point_id, 0) + 1 / (60 + rank)
#         documents[point_id] = document

#     for rank, point in enumerate(keyword_results, 1):

#         point_id = str(point.id)

#         payload = point.payload
#         metadata = payload.get("metadata", {})

#         from langchain_core.documents import Document

#         document = Document(
#             page_content=payload.get("page_content", ""),
#             metadata=metadata
#         )

#         rrf_scores[point_id] = rrf_scores.get(point_id, 0) + 1 / (60 + rank)
#         documents[point_id] = document

#     # 4. Select the best five chunks
#     ranked_ids = sorted(
#         rrf_scores,
#         key=rrf_scores.get,
#         reverse=True
#     )[:5]

#     relevant_chunks = []

#     for point_id in ranked_ids:

#         document = documents[point_id]

#         print("\nRRF score:", rrf_scores[point_id])
#         print("Retrieved content:", document.page_content[:500])
#         print("Retrieved metadata:", document.metadata)

#         source = document.metadata.get("source", "Unknown source")
#         title = document.metadata.get("title", "Untitled document")

#         relevant_chunks.append(f"""
# Source: {title}
# Reference: {source}

# Content:
# {document.page_content}
# """)

#     return "\n\n".join(relevant_chunks)

# def generate_rag_answer(question: str, session_id: str):
#     settings = get_company_configuration()["settings"]
#     company_name = settings["company_name"]
#     agent_name = settings["agent_name"]
#     system_prompt = settings["system_prompt"]

#     # 1. Get previous conversation
#     history = get_chat_history(session_id)

#     # 2. Retrieve relevant company information
#     context = retrieve_context(question)

#     # 3. Generate the configured assistant response
#     answer = generate_answer(
#         question,
#         context,
#         history,
#         company_name=company_name,
#         agent_name=agent_name,
#         system_prompt=system_prompt,
#     )

#     if answer is None:
#         answer = build_fallback_response(settings)

#     # 4. Check whether the lead form was already shown
#     lead_status = get_lead_capture_status(session_id)

#     show_lead_form = False

#     # 5. Detect buying interest only if the form has not appeared
#     if lead_status == "not_shown":
#         is_potential_lead = detect_lead_intent(
#             question,
#             history,
#             company_name=company_name,
#             agent_name=agent_name,
#         )

#         if is_potential_lead:
#             show_lead_form = True
#             mark_lead_form_shown(session_id)

#     # 6. Save the conversation
#     save_chat_message(session_id, question, answer)

#     return {
#         "answer": answer,
#         "show_lead_form": show_lead_form
#     }











"""Retrieve company context and orchestrate chat response generation."""

from threading import Lock

from qdrant_client import models
from app.vector_db.vector_store import get_vector_store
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

_text_index_ready = False
_text_index_lock = Lock()


def build_fallback_response(settings: dict) -> str:
    fallback_message = settings.get("fallback_message")
    if not isinstance(fallback_message, str) or not fallback_message.strip():
        raise ValueError("A valid fallback message is not configured.")

    company_name = settings["company_name"]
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

        client = get_qdrant_client()
        collection = client.get_collection(COLLECTION_NAME)

        if "page_content" not in collection.payload_schema:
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

        rrf_scores[point_id] = rrf_scores.get(point_id, 0) + 1 / (60 + rank)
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

        rrf_scores[point_id] = rrf_scores.get(point_id, 0) + 1 / (60 + rank)
        documents[point_id] = document

    # 4. Select the best five chunks
    ranked_ids = sorted(
        rrf_scores,
        key=rrf_scores.get,
        reverse=True
    )[:5]

    relevant_chunks = []

    for point_id in ranked_ids:

        document = documents[point_id]

        print("\nRRF score:", rrf_scores[point_id])
        print("Retrieved content:", document.page_content[:500])
        print("Retrieved metadata:", document.metadata)

        source = document.metadata.get("source", "Unknown source")
        title = document.metadata.get("title", "Untitled document")

        relevant_chunks.append(f"""
Source: {title}
Reference: {source}

Content:
{document.page_content}
""")

    return "\n\n".join(relevant_chunks)

def generate_rag_answer(question: str, session_id: str):

    # 1. Get company configuration
    settings = get_company_configuration()["settings"]

    company_name = settings["company_name"]
    agent_name = settings["agent_name"]
    system_prompt = settings["system_prompt"]

    # 2. Get previous chat history
    history = get_chat_history(session_id)

    # 3. Retrieve relevant company information from Qdrant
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
    #Because now we need to receive two results from one LLM call instead of making separate calls.
    if isinstance(llm_result, dict):
        answer = llm_result.get("answer")
        is_potential_lead = (
            llm_result.get("is_potential_lead") is True
        )
    else:
        answer = llm_result
        is_potential_lead = False

    # 5. Use fallback if the LLM cannot answer
    if answer is None or not isinstance(answer, str) or not answer.strip():

        answer = build_fallback_response(settings)

        if is_potential_lead:
            answer += " Would you like our team to contact you?"

    # 6. Check whether the lead form was already shown
    lead_status = get_lead_capture_status(session_id)

    show_lead_form = False

    # 7. Show the lead form only when appropriate
    if lead_status == "not_shown" and is_potential_lead:

        show_lead_form = True

        mark_lead_form_shown(session_id)

    # 8. Save the conversation
    save_chat_message(session_id, question, answer)

    # 9. Return the response in the existing API format
    return {
        "answer": answer,
        "show_lead_form": show_lead_form
    }