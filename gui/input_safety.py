"""Bound requests before multipart parsing, then validate uploaded text."""
import tempfile
from pathlib import Path

from fastapi.responses import JSONResponse
from agent.llm.safety import BODY_BYTES, CODE_BYTES, SafetyViolation, decode_code, validate_inputs


class AuditBodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or scope.get('path') not in (
            '/api/audit/enhanced', '/api/audit/enhanced/stream',
        ):
            return await self.app(scope, receive, send)
        # Buffer only the bounded form; multipart never sees an oversized body.
        chunks = []
        total = 0
        while True:
            message = await receive()
            if message['type'] == 'http.disconnect':
                return
            body = message.get('body', b'')
            total += len(body)
            if total > BODY_BYTES:
                response = JSONResponse({'error': str(SafetyViolation('body_limit'))}, status_code=413)
                return await response(scope, receive, send)
            chunks.append(body)
            if not message.get('more_body', False):
                break
        sent = False
        async def replay():
            nonlocal sent
            if not sent:
                sent = True
                return {'type': 'http.request', 'body': b''.join(chunks), 'more_body': False}
            return await receive()
        await self.app(scope, replay, send)


def form_options(output_language, coverage_profile, seed):
    from agent.schemas.run_types import AuditRunOptions
    if seed is not None and seed != '':
        if not seed.isascii() or not seed.isdecimal():
            raise ValueError('Invalid seed')
        seed = int(seed)
    else:
        seed = None
    return AuditRunOptions(output_language=output_language, coverage_profile=coverage_profile, seed=seed)


async def prepare_upload(problem, model, upload):
    path = None
    try:
        validate_inputs(problem, model)
        if upload is None or not upload.filename:
            return None
        content = bytearray()
        while len(content) <= CODE_BYTES:
            chunk = await upload.read(min(8192, CODE_BYTES + 1 - len(content)))
            if not chunk:
                break
            content.extend(chunk)
        decode_code(bytes(content))
        with tempfile.NamedTemporaryFile(mode='wb', delete=False, suffix='.py') as destination:
            path = destination.name
            destination.write(content)
        return path
    except BaseException:
        if path:
            Path(path).unlink(missing_ok=True)
        raise
    finally:
        if upload is not None:
            await upload.close()
