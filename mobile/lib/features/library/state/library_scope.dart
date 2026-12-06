import 'package:flutter/widgets.dart';

import 'library_controller.dart';

/// Disponibiliza o [LibraryController] para a arvore de widgets.
///
/// Fica acima do shell principal para que "Catálogo" e "Minha Biblioteca"
/// compartilhem o mesmo estado (adicionar um jogo reflete nas duas abas).
class LibraryScope extends InheritedNotifier<LibraryController> {
  const LibraryScope({super.key, required LibraryController controller, required super.child})
      : super(notifier: controller);

  static LibraryController of(BuildContext context) {
    final LibraryScope? scope = context.dependOnInheritedWidgetOfExactType<LibraryScope>();
    assert(scope != null, 'LibraryScope não encontrado na árvore de widgets.');
    return scope!.notifier!;
  }

  /// Igual a [of], mas devolve `null` quando não há [LibraryScope] acima.
  ///
  /// Útil em contextos fora do shell (ex.: folhas modais, que ficam acima do
  /// [LibraryScope] na árvore) e ao abrir telas de forma isolada nos testes.
  static LibraryController? maybeOf(BuildContext context) {
    return context.getInheritedWidgetOfExactType<LibraryScope>()?.notifier;
  }
}
