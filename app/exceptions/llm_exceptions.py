class BaseExceptionTemplate(Exception):
    """Base exception for all system errors.

    Attributes:
        message (str): The error message.
        error_code (int): The associated error code.
    """
    def __init__(self, message: str, error_code: int ):
        """Initializes the BaseExceptionTemplate.

        Args:
            message (str): The error message.
            error_code (int): The associated error code.
        """
        super().__init__(message)
        self.message = message
        self.error_code = error_code
    
    def get_error(self):
        """Returns the error code and message.

        Returns:
            tuple[int, str]: A tuple containing the error code and the error message.
        """
        return self.error_code,self.message


class ExtractionSchemaNotFound(BaseExceptionTemplate):
    """Exception raised when a document's schema is not found or yet to be implemented."""
    def __init__(self, message: str = "document's schema is not found or yet to be implemented", error_code: int = 450):
        """Initializes ExtractionSchemaNotFound.

        Args:
            message (str): Error message. Defaults to "document's schema is not found or yet to be implemented".
            error_code (int): Error code. Defaults to 450.
        """
        super().__init__(message, error_code)

class LLMExtractionFailure(BaseExceptionTemplate):
    """Exception raised when the LLM fails to extract data."""
    def __init__(self, message: str = "LLM failed to extract data", error_code: int = 451):
        """Initializes LLMExtractionFailure.

        Args:
            message (str): Error message. Defaults to "LLM failed to extract data".
            error_code (int): Error code. Defaults to 451.
        """
        super().__init__(message, error_code)
        
        
        
class LLMGeneralFailure(BaseExceptionTemplate):
    """Exception raised when there is a general LLM failure."""
    def __init__(self, message: str = "General LLM failure", error_code: int = 452):
        """Initializes LLMGeneralFailure.

        Args:
            message (str): Error message. Defaults to "General LLM failure".
            error_code (int): Error code. Defaults to 452.
        """
        super().__init__(message, error_code)
