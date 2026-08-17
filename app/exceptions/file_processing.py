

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

class DocumentTypeNotSupported(BaseExceptionTemplate):
    """Exception raised when a document's type is not supported."""
    def __init__(self, message: str = "document's type is not supported", error_code: int = 470):
        """Initializes DocumentTypeNotSupported.

        Args:
            message (str): Error message. Defaults to "document's type is not supported".
            error_code (int): Error code. Defaults to 470.
        """
        super().__init__(message, error_code)

class DocumentProcessingError(BaseExceptionTemplate):
    """Exception raised when there is an error processing document's content."""
    def __init__(self, message: str = "error in processing document's content", error_code: int = 471):
        """Initializes DocumentProcessingError.

        Args:
            message (str): Error message. Defaults to "error in processing document's content".
            error_code (int): Error code. Defaults to 471.
        """
        super().__init__(message, error_code)
