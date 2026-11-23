from qdrant_client import AsyncQdrantClient, models

from app.config import get_settings


class QdrantStore:

    def __init__(self):

        settings = get_settings()

        self.collection = settings.QDRANT_COLLECTION
        self.dimension = settings.EMBEDDING_DIMENSION

        self.client = AsyncQdrantClient(
            url=settings.QDRANT_URL,
            check_compatibility=False,
        )

    async def initialize(self):

        exists = await self.client.collection_exists(
            collection_name=self.collection
        )

        if not exists:

            await self.client.create_collection(
                collection_name=self.collection,
                vectors_config=models.VectorParams(
                    size=self.dimension,
                    distance=models.Distance.COSINE,
                ),
            )

            for field in [
                "product_id",
                "category_id",
                "document_type",
            ]:
                await self.client.create_payload_index(
                    collection_name=self.collection,
                    field_name=field,
                    field_schema=models.PayloadSchemaType.KEYWORD,
                )

    async def upsert(self, points):

        await self.client.upsert(
            collection_name=self.collection,
            points=points,
            wait=True,
        )

    async def search(
        self,
        vector,
        limit: int = 5,
        document_type: str | None = None,
        category_ids: list[str] | None = None,
    ):

        must: list[models.Condition] = []

        if document_type:
            must.append(
                models.FieldCondition(
                    key="document_type",
                    match=models.MatchValue(value=document_type),
                )
            )

        if category_ids:
            must.append(
                models.FieldCondition(
                    key="category_id",
                    match=models.MatchAny(any=category_ids),
                )
            )

        query_filter = models.Filter(must=must) if must else None

        return await self.client.query_points(
            collection_name=self.collection,
            query=vector,
            query_filter=query_filter,
            limit=limit,
            with_payload=True,
        )

    async def delete_by_ids(self, point_ids: list[str]):

        if not point_ids:
            return

        await self.client.delete(
            collection_name=self.collection,
            points_selector=models.PointIdsList(
                points=point_ids,
            ),
            wait=True,
        )

    async def scroll_product_index(self) -> dict[str, dict]:
        """Return product_id -> {point_id, content_hash, payload} for sync."""

        indexed: dict[str, dict] = {}
        offset = None

        while True:
            points, offset = await self.client.scroll(
                collection_name=self.collection,
                scroll_filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="document_type",
                            match=models.MatchValue(value="product"),
                        )
                    ]
                ),
                limit=100,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )

            for point in points:
                payload = point.payload or {}
                product_id = payload.get("product_id")

                if not product_id:
                    continue

                indexed[product_id] = {
                    "point_id": str(point.id),
                    "content_hash": payload.get("content_hash"),
                    "payload": payload,
                }

            if offset is None:
                break

        return indexed

    async def close(self):
        await self.client.close()
