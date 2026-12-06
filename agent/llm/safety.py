"""Bounded data handling, not a semantic prompt-injection detector."""
import base64
import json
import logging
import re
import unicodedata
from pathlib import Path

logger = logging.getLogger(__name__)
PROBLEM_BYTES = 16 * 1024
CODE_BYTES = 64 * 1024
TEXT_BYTES = 8192
CONTEXT_BYTES = 256 * 1024
HTTP_RESPONSE_BYTES = 512 * 1024
MODEL_RESPONSE_BYTES = 128 * 1024
BODY_BYTES = 1024 * 1024


class SafetyViolation(ValueError, RuntimeError):
    """Only fixed public text; reason is a private, application-owned code."""
    def __init__(self, reason='input_limit', *, status_code=413):
        self.reason = reason
        self.status_code = status_code
        super().__init__('La entrada o respuesta no cumple los límites de seguridad de la auditoría.')
        logger.warning('safety_rejected reason=%s', reason)


def screening_counts(text):
    """Inspect a bounded copy; signals are advisory and never grant authority."""
    copy = unicodedata.normalize('NFKC', text)
    invisible = sum(unicodedata.category(c) == 'Cf' for c in copy)
    encoded = 0
    # One layer only, bounded candidates; never return decoded data to prompts.
    candidates = list(re.finditer(r'(?<![\w])[A-Za-z0-9+/=]{24,512}(?![\w])', copy))
    for match in candidates[:32]:
        token = match.group()
        try:
            # Advisory: check for base64 or hex that looks like printable ASCII
            if len(token) % 2 == 0 and re.fullmatch(r'[0-9a-fA-F]+', token):
                decoded = bytes.fromhex(token)
            else:
                decoded = base64.b64decode(token, validate=True)

            if decoded and all(c in (9, 10, 13) or 32 <= c < 127 for c in decoded):
                encoded += 1
        except Exception:
            # Advisory signal only, ignore failures
            pass
    return {'invisible_count': invisible, 'encoded_count': encoded}


def check_text(text, limit, reason):
    try:
        size = len(text.encode('utf-8'))
    except (UnicodeError, AttributeError):
        raise SafetyViolation('invalid_text', status_code=400) from None
    if size > limit:
        raise SafetyViolation(reason)
    counts = screening_counts(text)
    if any(counts.values()):
        logger.info('safety_signal bytes=%d invisible_count=%d encoded_count=%d',
                    size, counts['invisible_count'], counts['encoded_count'])
    return text


def validate_inputs(problem_statement=None, model=None):
    if problem_statement is not None:
        check_text(problem_statement, PROBLEM_BYTES, 'problem_limit')
    if model is not None:
        if len(model) > 200:
            raise SafetyViolation('model_limit')
        check_text(model, 800, 'model_limit')


def decode_code(data):
    if len(data) > CODE_BYTES:
        raise SafetyViolation('code_limit')
    try:
        return check_text(data.decode('utf-8'), CODE_BYTES, 'code_limit')
    except UnicodeError:
        raise SafetyViolation('invalid_utf8', status_code=400) from None


def read_code(path):
    with Path(path).open('rb') as source:
        return decode_code(source.read(CODE_BYTES + 1))


def check_context(payload):
    text = json.dumps(payload, ensure_ascii=False)
    return check_text(text, CONTEXT_BYTES, 'context_limit')
