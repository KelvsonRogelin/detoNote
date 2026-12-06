import 'package:flutter/widgets.dart';

import 'notifications_controller.dart';

/// Disponibiliza o [NotificationsController] para a arvore de widgets.
///
/// Fica acima do shell principal para que o sino do header e qualquer tela
/// compartilhem o mesmo estado (badge e lista sempre em sincronia).
class NotificationsScope extends InheritedNotifier<NotificationsController> {
  const NotificationsScope({
    super.key,
    required NotificationsController controller,
    required super.child,
  }) : super(notifier: controller);

  static NotificationsController of(BuildContext context) {
    final NotificationsScope? scope =
        context.dependOnInheritedWidgetOfExactType<NotificationsScope>();
    assert(scope != null, 'NotificationsScope não encontrado na árvore de widgets.');
    return scope!.notifier!;
  }

  /// Igual a [of], mas devolve `null` quando nao ha [NotificationsScope] acima.
  ///
  /// Usado pelo sino fora do shell (ex.: folhas modais, testes isolados).
  static NotificationsController? maybeOf(BuildContext context) {
    return context.getInheritedWidgetOfExactType<NotificationsScope>()?.notifier;
  }
}
