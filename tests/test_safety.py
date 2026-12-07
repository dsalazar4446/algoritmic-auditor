# -*- coding: utf-8 -*-
"""Tests for agent/llm/safety.py - OWASP bounded inputs and validation helpers."""
import pytest
import base64
from pathlib import Path
import tempfile

from agent.llm.safety import (
    SafetyViolation,
    PROBLEM_BYTES,
    CODE_BYTES,
    TEXT_BYTES,
    CONTEXT_BYTES,
    HTTP_RESPONSE_BYTES,
    MODEL_RESPONSE_BYTES,
    BODY_BYTES,
    screening_counts,
    check_text,
    validate_inputs,
    decode_code,
    read_code,
    check_context,
)


class TestSafetyConstants:
    """Verify all shared limits are defined with expected values."""

    def test_problem_bytes(self):
        assert PROBLEM_BYTES == 16 * 1024

    def test_code_bytes(self):
        assert CODE_BYTES == 64 * 1024

    def test_text_bytes(self):
        assert TEXT_BYTES == 8192

    def test_context_bytes(self):
        assert CONTEXT_BYTES == 256 * 1024

    def test_http_response_bytes(self):
        assert HTTP_RESPONSE_BYTES == 512 * 1024

    def test_model_response_bytes(self):
        assert MODEL_RESPONSE_BYTES == 128 * 1024

    def test_body_bytes(self):
        assert BODY_BYTES == 1024 * 1024


class TestSafetyViolation:
    """Test SafetyViolation exception behavior."""

    def test_default_reason_and_status(self):
        exc = SafetyViolation()
        assert exc.reason == 'input_limit'
        assert exc.status_code == 413

    def test_custom_reason_and_status(self):
        exc = SafetyViolation('problem_limit', status_code=400)
        assert exc.reason == 'problem_limit'
        assert exc.status_code == 400

    def test_inheritance(self):
        exc = SafetyViolation('test_reason')
        assert isinstance(exc, ValueError)
        assert isinstance(exc, RuntimeError)


class TestScreeningCounts:
    """Test auxiliary screening - detects invisible chars and encoded content."""

    def test_normal_text(self):
        counts = screening_counts("hello world")
        assert counts['invisible_count'] == 0
        assert counts['encoded_count'] == 0

    def test_invisible_chars(self):
        # Zero-width space, BOM, etc. are category Cf
        text = "hello​world﻿"
        counts = screening_counts(text)
        assert counts['invisible_count'] == 2
        assert counts['encoded_count'] == 0

    def test_base64_detection(self):
        # Valid base64 that decodes to printable ASCII, >= 24 chars
        text = "SGVsbG8gd29ybGQhSGVsbG8gd29ybGQh"  # Longer base64
        counts = screening_counts(text)
        assert counts['encoded_count'] >= 1

    def test_hex_detection(self):
        # Valid hex that decodes to printable ASCII, >= 24 chars
        text = "48656c6c6f20776f726c6448656c6c6f20776f726c64"  # Longer hex
        counts = screening_counts(text)
        assert counts['encoded_count'] >= 1

    def test_encoded_limit_32_candidates(self):
        # Test that only first 32 candidates are checked
        text = " ".join(["SGVsbG8="] * 40)  # 40 base64 tokens
        counts = screening_counts(text)
        assert counts['encoded_count'] <= 32

    def test_non_printable_decoded_not_counted(self):
        # Base64 that decodes to non-printable should not count
        text = base64.b64encode(b'\x00\x01\x02').decode()
        counts = screening_counts(text)
        assert counts['encoded_count'] == 0

    def test_original_text_not_modified(self):
        # screening_counts should not modify the original text
        original = "hello​world"
        counts = screening_counts(original)
        # Original should be unchanged (NFKC is applied on copy)
        assert "​" in original


class TestCheckText:
    """Test check_text validation with limits and screening."""

    def test_valid_text_within_limit(self):
        result = check_text("hello", TEXT_BYTES, 'test_limit')
        assert result == "hello"

    def test_empty_text(self):
        result = check_text("", TEXT_BYTES, 'test_limit')
        assert result == ""

    def test_text_exceeds_limit(self):
        long_text = "x" * (TEXT_BYTES + 1)
        with pytest.raises(SafetyViolation) as exc_info:
            check_text(long_text, TEXT_BYTES, 'test_limit')
        assert exc_info.value.reason == 'test_limit'

    def test_invalid_utf8_raises(self):
        # check_text receives str (already decoded), so invalid UTF-8
        # cannot be passed directly. This is tested in decode_code instead.
        pass

    def test_unicode_text_size_calculation(self):
        # Multi-byte UTF-8 characters count correctly
        text = "héllo"  # é is 2 bytes in UTF-8
        size = len(text.encode('utf-8'))
        assert size == 6  # h(1) + é(2) + l(1) + l(1) + o(1)
        result = check_text(text, size, 'test_limit')
        assert result == text

    def test_unicode_exceeds_byte_limit(self):
        # Many multi-byte chars can exceed byte limit while char count is low
        text = "é" * 5000  # Each é is 2 bytes = 10000 bytes
        with pytest.raises(SafetyViolation):
            check_text(text, 8000, 'test_limit')


class TestValidateInputs:
    """Test validate_inputs for problem_statement and model."""

    def test_valid_problem_statement(self):
        validate_inputs(problem_statement="Valid problem")

    def test_problem_statement_too_long(self):
        long_problem = "x" * (PROBLEM_BYTES + 1)
        with pytest.raises(SafetyViolation) as exc_info:
            validate_inputs(problem_statement=long_problem)
        assert exc_info.value.reason == 'problem_limit'

    def test_valid_model(self):
        validate_inputs(model="valid-model-name")

    def test_model_too_long(self):
        long_model = "x" * 201
        with pytest.raises(SafetyViolation) as exc_info:
            validate_inputs(model=long_model)
        assert exc_info.value.reason == 'model_limit'

    def test_model_invalid_chars(self):
        # Model with invalid UTF-8 should be caught by check_text
        # This tests the 800 byte limit on model name
        long_model = "é" * 500  # 1000 bytes, exceeds 800
        with pytest.raises(SafetyViolation):
            validate_inputs(model=long_model)

    def test_none_values_allowed(self):
        validate_inputs(problem_statement=None, model=None)


class TestDecodeCode:
    """Test decode_code for bounded UTF-8 code reading."""

    def test_valid_utf8_code(self):
        code = "def hello():\n    return 'world'"
        result = decode_code(code.encode('utf-8'))
        assert result == code

    def test_code_exceeds_limit(self):
        long_code = "x" * (CODE_BYTES + 1)
        with pytest.raises(SafetyViolation) as exc_info:
            decode_code(long_code.encode('utf-8'))
        assert exc_info.value.reason == 'code_limit'

    def test_invalid_utf8_raises(self):
        invalid = b'\xff\xfe'  # Invalid UTF-8
        with pytest.raises(SafetyViolation) as exc_info:
            decode_code(invalid)
        assert exc_info.value.reason == 'invalid_utf8'
        assert exc_info.value.status_code == 400

    def test_exact_limit_allowed(self):
        code = "x" * CODE_BYTES
        result = decode_code(code.encode('utf-8'))
        assert result == code


class TestReadCode:
    """Test read_code reads file with limit+1 and validates."""

    def test_read_valid_file(self):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("def test():\n    return 42\n")
            f.flush()
            path = f.name

        try:
            result = read_code(path)
            assert "def test():" in result
        finally:
            Path(path).unlink()

    def test_read_file_exceeds_limit(self):
        long_content = "x" * (CODE_BYTES + 100)
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write(long_content)
            f.flush()
            path = f.name

        try:
            with pytest.raises(SafetyViolation) as exc_info:
                read_code(path)
            assert exc_info.value.reason == 'code_limit'
        finally:
            Path(path).unlink()

    def test_read_nonexistent_file(self):
        with pytest.raises(FileNotFoundError):
            read_code("/nonexistent/path.py")


class TestCheckContext:
    """Test check_context validates JSON payload size."""

    def test_valid_small_payload(self):
        payload = {"key": "value", "number": 42}
        result = check_context(payload)
        assert "key" in result

    def test_payload_exceeds_limit(self):
        large_payload = {"data": "x" * (CONTEXT_BYTES + 1)}
        with pytest.raises(SafetyViolation) as exc_info:
            check_context(large_payload)
        assert exc_info.value.reason == 'context_limit'

    def test_nested_payload(self):
        payload = {"nested": {"deep": {"value": "test"}}}
        result = check_context(payload)
        assert "nested" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])