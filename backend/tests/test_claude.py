"""
Testes da chamada ao Claude com o SDK real e a rede simulada.

Usar o SDK real faz o teste falhar se uma versao nova remover um parametro.
"""

import json

import anthropic
import httpx2
import pytest

from app.config import get_settings
from app.services.translator import MedicalTranslator
from app.services.validator import DocumentValidator


def fake_client(sent: list, content: list, stop_reason: str = "end_turn") -> anthropic.Anthropic:
    def answer(request):
        sent.append(json.loads(request.content))
        return httpx2.Response(
            200,
            json={
                "id": "msg_1",
                "type": "message",
                "role": "assistant",
                "model": "claude-sonnet-5-6",
                "content": content,
                "stop_reason": stop_reason,
                "stop_sequence": None,
                "usage": {"input_tokens": 1, "output_tokens": 1},
            },
        )

    return anthropic.Anthropic(
        api_key="test-key",
        http_client=httpx2.Client(transport=httpx2.MockTransport(answer)),
    )


def reply(data: dict) -> list:
    """Resposta com um bloco de raciocinio antes do texto, como nos modelos atuais."""
    return [
        {"type": "thinking", "thinking": "", "signature": "x"},
        {"type": "text", "text": json.dumps(data)},
    ]


def test_translate_reads_text_after_thinking():
    sent = []
    translator = MedicalTranslator(api_key="test-key", use_cache=False)
    translator.client = fake_client(sent, reply({"resumo": "Tudo bem", "glossario": {}, "alertas": []}))

    result = translator.translate_text("Hemoglobina: 10,2 g/dL", "Exame de Sangue")

    assert result["resumo"] == "Tudo bem"
    assert sent[0]["model"] == get_settings().claude_model
    assert "temperature" not in sent[0]


def test_validate_text_accepts_medical_document():
    sent = []
    validator = DocumentValidator(api_key="test-key")
    validator.use_cache = False
    validator.client = fake_client(
        sent, reply({"is_valid": True, "document_type": "laudo", "message": "Documento medico"})
    )

    text = "HEMOGRAMA COMPLETO\nPaciente: Maria\nHemoglobina: 10,2 g/dL (ref. 12,0 a 16,0)\nCRM 1234"
    result = validator.validate_text(text)

    assert result["is_valid"] is True
    assert "temperature" not in sent[0]


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens"])
def test_translate_reports_unusable_answer(stop_reason):
    translator = MedicalTranslator(api_key="test-key", use_cache=False)
    translator.client = fake_client([], reply({"resumo": "parcial"}), stop_reason)

    with pytest.raises(Exception, match="IA"):
        translator.translate_text("Hemoglobina: 10,2 g/dL", "Exame de Sangue")
