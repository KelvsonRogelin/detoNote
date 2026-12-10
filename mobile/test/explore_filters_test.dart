import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:gamehub_mobile/core/models/catalog.dart';
import 'package:gamehub_mobile/core/network/api_client.dart';
import 'package:gamehub_mobile/core/network/api_scope.dart';
import 'package:gamehub_mobile/core/theme/app_theme.dart';
import 'package:gamehub_mobile/features/explore/presentation/explore_screen.dart';
import 'package:gamehub_mobile/features/library/data/library_repository.dart';
import 'package:gamehub_mobile/features/library/state/library_controller.dart';
import 'package:gamehub_mobile/features/library/state/library_scope.dart';

void main() {
  test('rótulo de gênero traz a grafia correta', () {
    expect(genreLabel('Acao'), 'Ação');
    expect(genreLabel('RPG de Acao'), 'RPG de Ação');
    expect(genreLabel('Roguelike'), 'Roguelike');
    expect(genreLabel(null), '');
  });

  testWidgets('botão Filtros abre as opções e mantém os selecionados à vista', (
    WidgetTester tester,
  ) async {
    Uri? lastGamesUri;
    final MockClient httpClient = MockClient((http.Request request) async {
      switch (request.url.path) {
        case '/api/v1/platforms':
          return http.Response(
            jsonEncode(<String, dynamic>{
              'data': <dynamic>[
                <String, dynamic>{'id': 1, 'name': 'PC'},
                <String, dynamic>{'id': 2, 'name': 'PlayStation 5'},
              ],
            }),
            200,
          );
        case '/api/v1/genres':
          return http.Response(
            jsonEncode(<String, dynamic>{
              'data': <dynamic>['Acao', 'RPG'],
            }),
            200,
          );
        case '/api/v1/games':
          lastGamesUri = request.url;
          return http.Response(
            jsonEncode(<String, dynamic>{
              'items': <dynamic>[
                <String, dynamic>{
                  'id': 1,
                  'title': 'Dredge',
                  'slug': 'dredge',
                  'genre': 'Acao',
                },
              ],
              'total': 1,
              'page': 1,
              'page_size': 20,
            }),
            200,
          );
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

    // O botão "Filtros" fica visível ao lado da busca, sem faixa rolavel.
    expect(find.text('Filtros'), findsOneWidget);

    await tester.tap(find.text('Filtros'));
    await tester.pumpAndSettle();

    // As plataformas ficam todas a vista (incluindo PC e PlayStation 5).
    expect(find.text('PLATAFORMAS'), findsOneWidget);
    expect(find.text('PC'), findsOneWidget);
    expect(find.text('PlayStation 5'), findsOneWidget);
    // O gênero aparece com a grafia correta.
    expect(find.text('Ação'), findsOneWidget);

    await tester.tap(find.text('PC'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('PlayStation 5'));
    await tester.pumpAndSettle();

    // Seleção múltipla: as duas plataformas vão na consulta ao catálogo.
    expect(
      lastGamesUri!.queryParametersAll['platform_id'],
      containsAll(<String>['1', '2']),
    );

    // Seleção múltipla de gêneros: "Ação" e "RPG" vão na mesma consulta.
    await tester.tap(find.text('Ação'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('RPG'));
    await tester.pumpAndSettle();
    expect(
      lastGamesUri!.queryParametersAll['genre'],
      containsAll(<String>['Acao', 'RPG']),
    );

    // Ordenação alfabética decrescente.
    await tester.ensureVisible(find.text('Título Z–A'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Título Z–A'));
    await tester.pumpAndSettle();
    expect(lastGamesUri!.queryParameters['sort'], 'desc');

    await tester.tap(find.text('Ver resultados'));
    await tester.pumpAndSettle();

    // Os filtros selecionados ficam à vista na barra de filtros ativos.
    expect(find.text('PC'), findsOneWidget);
    expect(find.text('PlayStation 5'), findsOneWidget);
    expect(find.text('Limpar'), findsOneWidget);

    await tester.pumpWidget(const SizedBox());
    library.dispose();
    api.dispose();
  });
}
