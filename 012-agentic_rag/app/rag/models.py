from pydantic import BaseModel, Field


class RetrievedDocument(BaseModel):

    product_id: str | None = None
    document_type: str = "product"
    title: str
    description: str | None = None
    handle: str | None = None
    categories: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    source: str = "medusa"
    score: float
    rerank_score: float | None = None
    citation_id: str | None = None


class SourceCitation(BaseModel):

    id: str
    product_id: str | None = None
    title: str
    handle: str | None = None
    source: str
    score: float


class RagAnswer(BaseModel):

    query: str
    rewritten_query: str
    answer: str
    sources: list[SourceCitation]
    documents: list[RetrievedDocument]
