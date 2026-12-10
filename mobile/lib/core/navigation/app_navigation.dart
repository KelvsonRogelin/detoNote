import 'package:flutter/foundation.dart';

/// Ponte de navegacao entre recursos que ficam fora da arvore de widgets
/// (por exemplo, o toque em uma notificacao do sistema) e o [HomeShell],
/// que e quem troca de aba.
///
/// O valor e um caminho interno do app, com os mesmos nomes usados no site
/// (`/desafios`, `/amigos`, `/minha-biblioteca`, `/suporte`). Quem quiser
/// navegar chama [open]; o shell consome o valor e zera em seguida.
class AppNavigation {
  AppNavigation._();

  /// Caminho interno pedido por ultimo (consumido pelo shell ao navegar).
  static final ValueNotifier<String?> target = ValueNotifier<String?>(null);

  /// Solicita a navegacao para um caminho interno do app.
  static void open(String? path) {
    if (path == null || path.isEmpty) return;
    target.value = path;
  }
}
