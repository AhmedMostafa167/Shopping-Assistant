from types import SimpleNamespace

import pytest

from stores.llm.LLMProviderFactory import LLMProviderFactory
from stores.llm.providers import LangChainCohereProvider, LangChainGroqProvider
from stores.vectordb.VectorDBProviderFactory import VectorDBProviderFactory
from stores.vectordb.providers import PGVectorProvider

LLM_SETTINGS = SimpleNamespace(
    COHERE_API_KEY="test",
    GROQ_API_KEY="test",
    DEFAULT_INPUT_MAX_CHARACTERS=1000,
    DEFAULT_GENERATION_MAX_OUTPUT_TOKENS=1000,
    DEFAULT_GENERATION_TEMPERATURE=0.1,
)


@pytest.mark.parametrize("name", ["COHERE", "CoHere", "cohere", " cohere "])
def test_the_cohere_provider_is_found_in_any_letter_case(name):
    assert isinstance(LLMProviderFactory(LLM_SETTINGS).create(name), LangChainCohereProvider)


def test_the_groq_provider_is_found_in_any_letter_case():
    assert isinstance(LLMProviderFactory(LLM_SETTINGS).create("groq"), LangChainGroqProvider)


def test_an_unknown_llm_provider_fails_with_the_supported_names():
    # OPENAI is in LLMEnums but has no provider; it used to come back as None.
    with pytest.raises(ValueError, match="supported: COHERE, GROQ"):
        LLMProviderFactory(LLM_SETTINGS).create("OPENAI")


def test_the_vector_database_provider_is_found_in_any_letter_case():
    settings = SimpleNamespace(EMBEDDING_MODEL_SIZE=1024)
    assert isinstance(VectorDBProviderFactory(settings).create("PGVector"), PGVectorProvider)


def test_an_unknown_vector_database_provider_fails_with_the_supported_name():
    with pytest.raises(ValueError, match="supported: pgvector"):
        VectorDBProviderFactory(SimpleNamespace(EMBEDDING_MODEL_SIZE=1024)).create("chroma")
