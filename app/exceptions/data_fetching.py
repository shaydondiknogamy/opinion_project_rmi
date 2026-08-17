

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


class EmptyContentError(BaseExceptionTemplate):
    """Exception raised when a document's content is empty."""
    def __init__(self, message: str = "document's content is empty", error_code: int = 460):
        """Initializes EmptyContentError.

        Args:
            message (str): Error message. Defaults to "document's content is empty".
            error_code (int): Error code. Defaults to 460.
        """
        super().__init__(message, error_code)

class DataFetchingError(BaseExceptionTemplate):
    """Exception raised when there is an error fetching document content."""
    def __init__(self, message: str = "error in fetching document content", error_code: int = 461):
        """Initializes DataFetchingError.

        Args:
            message (str): Error message. Defaults to "error in fetching document content".
            error_code (int): Error code. Defaults to 461.
        """
        super().__init__(message, error_code)
