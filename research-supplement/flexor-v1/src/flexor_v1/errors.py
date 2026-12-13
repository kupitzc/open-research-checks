class FlexorError(ValueError):
    def __init__(self, reason_code, message, status="rejected", details=None):
        super().__init__(message)
        self.reason_code = reason_code
        self.status = status
        self.details = details or {}
