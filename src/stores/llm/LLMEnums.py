from enum import Enum

class LLMEnums(Enum):
    OPENAI = "OPENAI"
    COHERE = "COHERE"
    GROQ = "GROQ"
    # A stand-in for load tests; see providers/FakeProvider.py.
    FAKE = "FAKE"


class CoHereEnums(Enum):
    SYSTEM = "SYSTEM"
    USER = "USER"   
    ASSISTANT = "CHATBOT"

    DOCUMENT = "search_document"
    QUERY = "search_query"


class DocumentTypeEnum(Enum):
    DOCUMENT = "document"
    QUERY = "query"