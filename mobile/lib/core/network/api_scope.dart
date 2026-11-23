import 'package:flutter/widgets.dart';

import 'api_client.dart';

/// Disponibiliza o [ApiClient] unico do app para a arvore de widgets.
///
/// Assim os repositorios (ex.: catalogo) reutilizam o mesmo cliente HTTP e o
/// token JWT carregado pela autenticacao, sem recriar conexoes.
class ApiScope extends InheritedWidget {
  const ApiScope({super.key, required this.client, required super.child});

  final ApiClient client;

  static ApiClient of(BuildContext context) {
    final ApiScope? scope = context.dependOnInheritedWidgetOfExactType<ApiScope>();
    assert(scope != null, 'ApiScope não encontrado na árvore de widgets.');
    return scope!.client;
  }

  @override
  bool updateShouldNotify(ApiScope oldWidget) => client != oldWidget.client;
}
