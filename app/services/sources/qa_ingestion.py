from app.vector_db.vector_store import store_document


def ingest_question_answer(question: str, answer: str, source_id: str) -> int:
    return store_document({
        "filename": f"manual-qa-{source_id}",
        "title": question,
        "content": f"Question: {question}\n\nAnswer: {answer}",
        "source_type": "qa",
        "source_id": source_id,
    })
