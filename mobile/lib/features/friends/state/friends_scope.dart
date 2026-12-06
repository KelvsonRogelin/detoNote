import 'package:flutter/widgets.dart';

import 'friends_controller.dart';

/// Disponibiliza o [FriendsController] para a arvore de widgets.
class FriendsScope extends InheritedNotifier<FriendsController> {
  const FriendsScope({
    super.key,
    required FriendsController controller,
    required super.child,
  }) : super(notifier: controller);

  static FriendsController of(BuildContext context) {
    final FriendsScope? scope =
        context.dependOnInheritedWidgetOfExactType<FriendsScope>();
    assert(scope != null, 'FriendsScope não encontrado na árvore de widgets.');
    return scope!.notifier!;
  }

  /// Igual a [of], mas devolve `null` quando nao ha [FriendsScope] acima.
  static FriendsController? maybeOf(BuildContext context) {
    return context.getInheritedWidgetOfExactType<FriendsScope>()?.notifier;
  }
}
