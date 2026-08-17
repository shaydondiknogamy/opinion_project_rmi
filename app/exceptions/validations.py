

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

class PropertyValidationFailure(BaseExceptionTemplate):
    """Exception raised when one or more document property validations fail.

    Attributes:
        message (str): The error message describing the validation failure.
        error_code (int): The associated error code, defaults to 480.
    """
    def __init__(self, message: str = "One or more property validations failed"):
        """Initializes the PropertyValidationFailure exception.

        Args:
            message (str): The error message. Defaults to "One or more property validations failed".
        """
        super().__init__(message, 480)
