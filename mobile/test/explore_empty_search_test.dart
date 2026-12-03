import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:gamehub_mobile/core/models/support.dart';
import 'package:gamehub_mobile/core/network/api_client.dart';
import 'package:gamehub_mobile/core/network/api_scope.dart';
import 'package:gamehub_mobile/core/theme/app_theme.dart';
import 'package:gamehub_mobile/features/explore/presentation/explore_screen.dart';
import 'package:gamehub_mobile/features/library/data/library_repository.dart';
import 'package:gamehub_mobile/features/library/state/library_controller.dart';
import 'package:gamehub_mobile/features/library/state/library_scope.dart';
import 'package:gamehub_mobile/features/support/presentation/support_screen.dart';

void main() {
  testWidgets('busca sem resultados permite solicitar a inclusão do jogo', (
    WidgetTester tester,
  ) async {
    final List<http.Request> gameRequests = <http.Request>[];
    final MockClient httpClient = MockClient((http.Request request) async {
      switch (request.url.path) {
        case '/api/v1/platforms':
        case '/api/v1/genres':
          return http.Response('{"data":[]}', 200);
        case '/api/v1/games':
          gameRequests.add(request);
          return http.Response(
            jsonEncode(<String, dynamic>{
              'items': <dynamic>[],
              'total': 0,
              'page': 1,
              'page_size': 20,
            }),
            200,
          );
        case '/api/v1/support':
          return http.Response('{"data":[]}', 200);
        default:
          return http.Response('{"detail":"not found"}', 404);
      }
    });
    final ApiClient api = ApiClient(
      httpClient: httpClient,
      baseUrl: 'http://localhost',
    );
    final LibraryController library = LibraryController(LibraryRepository(api));

    await tester.pumpWidget(
      ApiScope(
        client: api,
        child: MaterialApp(
          theme: AppTheme.dark(),
          home: LibraryScope(controller: library, child: const ExploreScreen()),
        ),
      ),
    );
    await tester.pumpAndSettle();

    await tester.enterText(find.byType(TextField).first, 'Super Mario World');
    await tester.pump(const Duration(milliseconds: 400));
    await tester.pumpAndSettle();

    expect(find.text('Jogo não encontrado no catálogo'), findsOneWidget);
    expect(
      find.text(
        'O jogo "Super Mario World" ainda não está cadastrado. '
        'Deseja solicitar a inclusão?',
      ),
      findsOneWidget,
    );
    expect(find.text('Solicitar inclusão do jogo'), findsOneWidget);
    expect(gameRequests.last.url.queryParameters['q'], 'Super Mario World');

    await tester.tap(find.text('Solicitar inclusão do jogo'));
    await tester.pumpAndSettle();

    expect(find.byType(SupportScreen), findsOneWidget);
    expect(find.text('Inclusão de jogo'), findsOneWidget);
    final List<TextField> fields = tester
        .widgetList<TextField>(find.byType(TextField))
        .toList();
    expect(fields[0].controller?.text, 'Incluir jogo: Super Mario World');
    expect(
      fields[1].controller?.text,
      'Gostaria de solicitar a inclusão do jogo Super Mario World '
      'no catálogo do DetoNOTE.',
    );

    await tester.pumpWidget(const SizedBox());
    library.dispose();
    api.dispose();
  });
}
