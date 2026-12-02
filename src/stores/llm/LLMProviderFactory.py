from .providers import FakeProvider, LangChainCohereProvider, LangChainGroqProvider
from .LLMEnums import LLMEnums

class LLMProviderFactory:
    def __init__(self, config: dict):
        self.config = config
    
    def create(self, provider: str = LLMEnums.COHERE.value):
        # Any letter case is accepted ("CoHere" was in the example settings). A name with no
        # provider fails here, at startup, instead of returning None and crashing later.
        name = provider.strip().upper()
        if name == LLMEnums.COHERE.value:
            return LangChainCohereProvider(
                api_key=self.config.COHERE_API_KEY,
                default_input_max_characters=self.config.DEFAULT_INPUT_MAX_CHARACTERS,
                default_generation_max_output_tokens=self.config.DEFAULT_GENERATION_MAX_OUTPUT_TOKENS,
                default_generation_temperature=self.config.DEFAULT_GENERATION_TEMPERATURE
            )
        if name == LLMEnums.GROQ.value:
            return LangChainGroqProvider(
                api_key=getattr(self.config, "GROQ_API_KEY", ""),
                default_input_max_characters=self.config.DEFAULT_INPUT_MAX_CHARACTERS,
                default_generation_max_output_tokens=self.config.DEFAULT_GENERATION_MAX_OUTPUT_TOKENS,
                default_generation_temperature=self.config.DEFAULT_GENERATION_TEMPERATURE
            )
        if name == LLMEnums.FAKE.value:
            # Load tests only: refused unless explicitly allowed, so it cannot serve customers.
            if not getattr(self.config, "ALLOW_FAKE_PROVIDER", False):
                raise ValueError("The FAKE provider is for load tests; set ALLOW_FAKE_PROVIDER=true to use it")
            return FakeProvider()
        raise ValueError(
            f"No LLM provider named {provider!r}; supported: {LLMEnums.COHERE.value}, {LLMEnums.GROQ.value}"
        )

