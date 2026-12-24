"""
Chamada unica a API do Claude, usada pelo tradutor, validador e detector de autoria
"""

import anthropic


def ask_claude(
    client: anthropic.Anthropic,
    *,
    model: str,
    max_tokens: int,
    effort: str,
    messages: list,
    system: str = None,
) -> str:
    """
    Envia a mensagem e devolve o texto da resposta.

    Os modelos atuais nao aceitam `temperature` e pensam antes de responder:
    `effort` controla o quanto pensam, e o raciocinio tambem conta em `max_tokens`.
    """
    params = {"system": system} if system else {}
    response = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        output_config={"effort": effort},
        messages=messages,
        **params,
    )

    if response.stop_reason == "refusal":
        raise ValueError("a IA recusou analisar este documento")
    if response.stop_reason == "max_tokens":
        raise ValueError("a resposta da IA ficou incompleta")

    # A resposta pode comecar com blocos de raciocinio; so o texto interessa.
    return "".join(block.text for block in response.content if block.type == "text")
