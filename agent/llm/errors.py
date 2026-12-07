"""Controlled error messages safe for audit events and public responses."""

class LLMStageError(RuntimeError):
    def __init__(self, stage: str, status_code=None):
        self.stage = stage
        self.status_code = status_code
        message = f"La IA falló durante {stage}. No se ha sustituido por el modo determinista."
        if status_code == 401:
            message += " OmniRoute rechazó la autenticación (HTTP 401); revisa la clave del servidor."
        elif status_code is not None:
            message += f" HTTP {status_code}."
        super().__init__(message)


class ProviderRequestError(RuntimeError):
    def __init__(self, message, status_code=None):
        self.status_code = status_code
        super().__init__(message)


def stage_error(error, stage):
    if isinstance(error, LLMStageError):
        return error
    status = error.status_code if isinstance(error, ProviderRequestError) else None
    return LLMStageError(stage, status)


def public_error(error):
    from agent.schemas.formal_spec import SpecConsistencyError
    from agent.llm.safety import SafetyViolation
    if isinstance(error, SafetyViolation):
        return str(error)
    if isinstance(error, SpecConsistencyError):
        return str(error)
    if isinstance(error, LLMStageError):
        return str(error)
    return "No se pudo completar la auditoría. Revisa la configuración del proveedor y vuelve a intentarlo."
