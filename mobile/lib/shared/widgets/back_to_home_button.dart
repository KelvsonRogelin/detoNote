import 'package:flutter/material.dart';

/// Seta "voltar" para as telas que vivem dentro do shell (abas).
///
/// As abas compartilham a mesma rota (ficam num `IndexedStack`), entao o
/// Flutter nao coloca o botao de voltar automaticamente como faz nas telas
/// empilhadas. Esta seta devolve o jogador para a Home; o gesto/botao de
/// voltar do sistema continua funcionando do mesmo jeito.
class BackToHomeButton extends StatelessWidget {
  const BackToHomeButton({super.key, required this.onPressed});

  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    return IconButton(
      tooltip: 'Voltar para o início',
      onPressed: onPressed,
      icon: const Icon(Icons.arrow_back),
    );
  }
}
