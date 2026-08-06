class APIException(Exception):
    """Base exception for project."""

    def __init__(self, message: str, code: str = "UNKNOWN_ERROR"):
        self.message = message
        self.code = code
        super().__init__(self.message)


class ValidationError(APIException):
    def __init__(self, message: str):
        super().__init__(message, "VALIDATION_ERROR")


class GeminiError(APIException):
    def __init__(self, message: str):
        super().__init__(message, "GEMINI_ERROR")


class ChromaError(APIException):
    def __init__(self, message: str):
        super().__init__(message, "CHROMA_ERROR")


class NotFoundError(APIException):
    def __init__(self, message: str):
        super().__init__(message, "NOT_FOUND_ERROR")


class MindmapError(APIException):
    def __init__(self, message: str):
        super().__init__(message, "MINDMAP_ERROR")


class MindCastleError(APIException):
    def __init__(self, message: str):
        super().__init__(message, "MINDCASTLE_ERROR")
