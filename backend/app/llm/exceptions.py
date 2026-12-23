class LLMError(Exception):
    """Safe base exception for language model failures."""


class OllamaUnavailableError(LLMError):
    pass


class ModelUnavailableError(LLMError):
    pass


class ConnectionFailureError(LLMError):
    pass


class InferenceTimeoutError(LLMError):
    pass


class InvalidResponseError(LLMError):
    pass


class InvalidJSONError(InvalidResponseError):
    pass


class SchemaValidationError(InvalidResponseError):
    pass


class ContextBudgetExceededError(LLMError):
    pass


class TruncatedOutputError(InvalidResponseError):
    pass


class ProviderRefusalError(InvalidResponseError):
    pass


class RetryExhaustedError(LLMError):
    pass
