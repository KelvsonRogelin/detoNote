"""Regras da biblioteca pessoal compartilhadas entre portal e API do app.

Centraliza a regra do marcador "Comprado" para que web e mobile se comportem
exatamente igual.
"""

from app.models.enums import GameStatus


def status_after_purchase(status: GameStatus) -> GameStatus:
    """Status resultante ao marcar "Comprado".

    Um jogo comprado que ainda estava so na "Lista de desejo" entra direto na
    fila da biblioteca ("Na fila"). Jogos que o jogador ja iniciou (Jogando,
    Pausado, Concluido, Abandonado) mantem o status atual.
    """
    if status == GameStatus.WANT_TO_PLAY:
        return GameStatus.BACKLOG
    return status
