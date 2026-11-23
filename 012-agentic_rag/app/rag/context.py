from app.rag.models import RetrievedDocument, SourceCitation


def assign_citations(
    documents: list[RetrievedDocument],
) -> list[RetrievedDocument]:

    cited: list[RetrievedDocument] = []

    for index, document in enumerate(documents, start=1):
        cited.append(
            document.model_copy(
                update={"citation_id": f"S{index}"}
            )
        )

    return cited


def build_context(documents: list[RetrievedDocument]) -> str:

    if not documents:
        return "No retrieved evidence."

    blocks: list[str] = []

    for document in documents:
        citation = document.citation_id or "S?"
        categories = ", ".join(document.categories) or "n/a"
        description = (document.description or "").strip() or "n/a"

        blocks.append(
            "\n".join(
                [
                    f"[{citation}]",
                    f"title: {document.title}",
                    f"product_id: {document.product_id or 'n/a'}",
                    f"handle: {document.handle or 'n/a'}",
                    f"categories: {categories}",
                    f"description: {description}",
                    f"source: {document.source}",
                ]
            )
        )

    return "\n\n".join(blocks)


def build_sources(
    documents: list[RetrievedDocument],
) -> list[SourceCitation]:

    sources: list[SourceCitation] = []

    for document in documents:
        sources.append(
            SourceCitation(
                id=document.citation_id or "S?",
                product_id=document.product_id,
                title=document.title,
                handle=document.handle,
                source=document.source,
                score=document.rerank_score or document.score,
            )
        )

    return sources
