import logging

from ollama import AsyncClient, ResponseError

from app.config import settings


logger = logging.getLogger(__name__)


class OllamaChatService:

    def __init__(self):

        self.model = settings.OLLAMA_CHAT_MODEL
        self.fallback_models = [
            model
            for model in [
                settings.OLLAMA_CHAT_MODEL,
                "llama3.2:latest",
            ]
            if model
        ]
        # Preserve order, drop duplicates.
        seen: set[str] = set()
        unique: list[str] = []
        for model in self.fallback_models:
            if model not in seen:
                seen.add(model)
                unique.append(model)
        self.fallback_models = unique

        self.client = AsyncClient(host=settings.OLLAMA_BASE_URL)

    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> str:

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        last_error: Exception | None = None

        for model in self.fallback_models:
            try:
                response = await self.client.chat(
                    model=model,
                    messages=messages,
                    options={
                        "temperature": 0.2,
                    },
                )

                if model != self.model:
                    logger.warning(
                        "Chat model fallback used: configured=%s actual=%s",
                        self.model,
                        model,
                    )

                message = response.get("message") or {}
                content = (message.get("content") or "").strip()

                if "</think>" in content:
                    content = content.split("</think>", 1)[-1].strip()

                return content

            except ResponseError as error:
                last_error = error
                logger.warning(
                    "Ollama chat failed for model=%s: %s",
                    model,
                    error,
                )
                continue

        raise RuntimeError(
            f"No usable Ollama chat model. Last error: {last_error}"
        )

    async def close(self):
        close = getattr(self.client, "close", None)
        if close is not None:
            result = close()
            if hasattr(result, "__await__"):
                await result
