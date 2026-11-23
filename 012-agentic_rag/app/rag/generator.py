from app.llm.ollama import OllamaChatService


SYSTEM_PROMPT = """You are a careful e-commerce assistant for a Medusa store.
Answer ONLY using the provided evidence blocks.
Rules:
- Do not invent product specifications, prices, inventory, or policies.
- If the evidence is insufficient, say what is missing.
- Cite supporting evidence using the citation ids like [S1], [S2].
- Prefer concise, helpful answers grounded in the evidence.
"""


class GroundedAnswerGenerator:

    def __init__(self, chat: OllamaChatService):
        self.chat = chat

    async def generate(
        self,
        query: str,
        context: str,
    ) -> str:

        user_prompt = (
            f"Customer question:\n{query}\n\n"
            f"Evidence:\n{context}\n\n"
            "Write the grounded answer with citations."
        )

        return await self.chat.generate(
            system_prompt=SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )
