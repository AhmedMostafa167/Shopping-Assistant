import asyncio
import math
from types import SimpleNamespace

import pytest
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage

from stores.llm.LLMProviderFactory import LLMProviderFactory
from stores.llm.providers import FakeProvider
from stores.llm.providers.FakeProvider import ScriptedChatModel

SETTINGS = dict(COHERE_API_KEY="", GROQ_API_KEY="", DEFAULT_INPUT_MAX_CHARACTERS=1000,
                DEFAULT_GENERATION_MAX_OUTPUT_TOKENS=1000, DEFAULT_GENERATION_TEMPERATURE=0.1)


def test_the_fake_provider_is_refused_unless_explicitly_allowed():
    with pytest.raises(ValueError, match="ALLOW_FAKE_PROVIDER"):
        LLMProviderFactory(SimpleNamespace(**SETTINGS)).create("FAKE")

    allowed = LLMProviderFactory(SimpleNamespace(**SETTINGS, ALLOW_FAKE_PROVIDER=True)).create("fake")
    assert isinstance(allowed, FakeProvider)


def tool_result(name: str, content: str) -> ToolMessage:
    return ToolMessage(content=content, name=name, tool_call_id="call_1")


def call(message) -> tuple[str, dict]:
    assert message.tool_calls, f"expected a tool call, got: {message.content!r}"
    return message.tool_calls[0]["name"], message.tool_calls[0]["args"]


def test_a_first_product_request_reads_memory_searches_then_answers():
    history = [SystemMessage("rules"), HumanMessage("I need a phone case under $15.")]

    assert call(ScriptedChatModel.next_message(history))[0] == "read_memory"

    history.append(tool_result("read_memory", "No stored facts."))
    name, args = call(ScriptedChatModel.next_message(history))
    assert (name, args["query"], args["max_price"]) == ("search_catalog", "I need a phone case under", 15.0)

    history.append(tool_result("search_catalog", "- Case A ($9.99)\n- Case B ($12.50)"))
    answer = ScriptedChatModel.next_message(history)
    assert not answer.tool_calls and "Case A" in answer.content


def test_a_stated_preference_is_stored_before_the_search():
    history = [HumanMessage("Hi"), HumanMessage("I always prefer black accessories. Find me a phone stand.")]

    assert call(ScriptedChatModel.next_message(history))[0] == "write_memory"  # not the first message: no read
    history.append(tool_result("write_memory", "Added fact_id=1"))
    assert call(ScriptedChatModel.next_message(history))[0] == "search_catalog"


def test_embeddings_are_repeatable_unit_vectors_and_reranking_keeps_three():
    provider = FakeProvider()
    provider.set_embedding_model("embed-english-v3.0", embedding_size=1024)

    first, again = provider.embed_texts(["phone case"]), provider.embed_texts(["phone case"])
    assert first == again and len(first[0]) == 1024
    assert math.isclose(sum(v * v for v in first[0]), 1.0, rel_tol=1e-9)
    assert asyncio.run(provider.rerank(list(range(5)), "phone case")) == [0, 1, 2]
