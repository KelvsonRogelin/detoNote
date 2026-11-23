import 'package:flutter/widgets.dart';

import 'auth_controller.dart';

/// Disponibiliza o [AuthController] para a arvore de widgets.
class AuthScope extends InheritedNotifier<AuthController> {
  const AuthScope({super.key, required AuthController controller, required super.child})
      : super(notifier: controller);

  static AuthController of(BuildContext context) {
    final AuthScope? scope = context.dependOnInheritedWidgetOfExactType<AuthScope>();
    assert(scope != null, 'AuthScope não encontrado na árvore de widgets.');
    return scope!.notifier!;
  }
}
