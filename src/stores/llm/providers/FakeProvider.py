"""A stand-in for the hosted model providers, for load tests only.

Against Groq's free tier a load test measures its rate limit, not this service. The fake keeps
everything else real: the agent loop and its tools, the checkpointer, memory, PostgreSQL and the
vector index. Each call waits as long as the real provider took in our measurements, because a
request waiting on a provider still holds a connection and a worker.

The factory creates it only when ALLOW_FAKE_PROVIDER is true.
"""
import asyncio
import hashlib
import math
import random
import re
import uuid

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

# Median latencies measured with the real providers (improvement log entries 3 and 4, and
# generation calls in the Langfuse traces of the October demo).
MODEL_CALL_SECONDS = 0.8
EMBEDDING_SECONDS = 0.19
RERANK_SECONDS = 0.21
# Cohere Rerank's default, which the application relies on.
RERANK_TOP_N = 3
CATEGORY = "electronics_cellphones"

PREFERENCE_WORDS = re.compile(r"\b(always|prefer|only buy|i'm a|my phone is)\b", re.IGNORECASE)
REQUEST_WORDS = re.compile(r"\b(find|show|need|looking for|recommend|want|do you sell)\b", re.IGNORECASE)
PRICE = re.compile(r"\$\s?(\d+(?:\.\d+)?)")


def _tool_call(name: str, args: dict) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"call_{uuid.uuid4().hex[:12]}",
                                              "type": "tool_call"}])


class ScriptedChatModel(BaseChatModel):
    """Follows the agent's tool protocol: read memory on a conversation's first message, store a
    stated preference, search for a product request, then answer from the results."""

    delay_seconds: float = MODEL_CALL_SECONDS

    @property
    def _llm_type(self) -> str:
        return "scripted-fake"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        raise NotImplementedError("the agent calls the model asynchronously")

    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        await asyncio.sleep(self.delay_seconds)
        return ChatResult(generations=[ChatGeneration(message=self.next_message(messages))])

    @staticmethod
    def next_message(messages: list) -> AIMessage:
        humans = [i for i, m in enumerate(messages) if isinstance(m, HumanMessage)]
        request = str(messages[humans[-1]].content)
        this_turn = messages[humans[-1] + 1:]
        called = {m.name for m in this_turn if isinstance(m, ToolMessage)}

        if len(humans) == 1 and "read_memory" not in called:
            return _tool_call("read_memory", {})
        if PREFERENCE_WORDS.search(request) and "write_memory" not in called:
            return _tool_call("write_memory", {"operation": "add", "fact": request[:200],
                                               "fact_type": "preference", "confidence": 0.9})
        if REQUEST_WORDS.search(request) and "search_catalog" not in called:
            price = PRICE.search(request)
            args = {"query": PRICE.sub("", request).strip(" .?!"), "category_name": CATEGORY, "top_k": 5}
            if price:
                args["max_price"] = float(price.group(1))
            return _tool_call("search_catalog", args)

        results = [m for m in this_turn if isinstance(m, ToolMessage) and m.name == "search_catalog"]
        if results:
            lines = [line for line in str(results[-1].content).splitlines() if line.startswith("- ")][:RERANK_TOP_N]
            return AIMessage(content="Here are some options:\n" + "\n".join(lines))
        return AIMessage(content="Got it. What are you looking for today?")


class FakeProvider:
    """Embeddings, reranking and generation, with measured delays and no network calls."""

    def __init__(self, **kwargs):
        self.generation_model_id = None
        self.embedding_model_id = None
        self.embedding_size = None
        self.reranking_model_id = None
        self.chat_model = None

    def set_generation_model(self, model_id: str):
        self.generation_model_id = f"fake:{model_id}"
        self.chat_model = ScriptedChatModel()

    def set_embedding_model(self, model_id: str, embedding_size: int):
        self.embedding_model_id = f"fake:{model_id}"
        self.embedding_size = embedding_size

    def set_reranking_model(self, model_id: str):
        self.reranking_model_id = f"fake:{model_id}"

    def _vector(self, text: str) -> list[float]:
        """A unit vector that is the same for the same text, so searches are repeatable."""
        rng = random.Random(hashlib.sha256(text.encode()).digest())
        values = [rng.gauss(0.0, 1.0) for _ in range(self.embedding_size)]
        norm = math.sqrt(sum(v * v for v in values))
        return [v / norm for v in values]

    def embed_texts(self, texts, document_type: str | None = None, *args, **kwargs) -> list[list[float]]:
        return [self._vector(text) for text in ([texts] if isinstance(texts, str) else texts)]

    async def aembed_texts(self, texts, document_type: str | None = None, **kwargs) -> list[list[float]]:
        await asyncio.sleep(EMBEDDING_SECONDS)
        return self.embed_texts(texts, document_type)

    async def rerank(self, retrieved_products: list, query: str):
        await asyncio.sleep(RERANK_SECONDS)
        return retrieved_products[:RERANK_TOP_N]
