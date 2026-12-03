import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:gamehub_mobile/core/models/catalog.dart';
import 'package:gamehub_mobile/core/models/library.dart';
import 'package:gamehub_mobile/core/network/api_client.dart';
import 'package:gamehub_mobile/core/theme/app_theme.dart';
import 'package:gamehub_mobile/features/explore/presentation/game_detail_screen.dart';
import 'package:gamehub_mobile/features/library/data/library_repository.dart';
import 'package:gamehub_mobile/features/library/state/library_controller.dart';
import 'package:gamehub_mobile/features/library/state/library_scope.dart';

void main() {
  const Game game = Game(
    id: 10,
    title: 'Elden Ring',
    slug: 'elden-ring',
    genre: 'RPG',
    description: 'Uma aventura nas Terras Intermédias.',
  );

  testWidgets('detalhe abre pela rota e permite adicionar à biblioteca', (
    WidgetTester tester,
  ) async {
    final _FakeLibraryController library = _FakeLibraryController(game);

    await _openGameDetail(tester, game, library);

    expect(tester.takeException(), isNull);
    expect(find.text('Uma aventura nas Terras Intermédias.'), findsOneWidget);
    expect(find.text('Adicionar à biblioteca'), findsOneWidget);

    await tester.tap(find.text('Adicionar à biblioteca'));
    await tester.pumpAndSettle();

    expect(tester.takeException(), isNull);
    expect(library.containsGame(game.id), isTrue);
    expect(find.text('Acessar na biblioteca'), findsOneWidget);

    library.dispose();
  });

  testWidgets('jogo existente abre sua ficha na biblioteca', (
    WidgetTester tester,
  ) async {
    final LibraryEntry entry = _makeEntry(game);
    final _FakeLibraryController library = _FakeLibraryController(
      game,
      initialEntries: <LibraryEntry>[entry],
    );

    await _openGameDetail(tester, game, library);

    expect(tester.takeException(), isNull);
    expect(find.text('Acessar na biblioteca'), findsOneWidget);

    await tester.tap(find.text('Acessar na biblioteca'));
    await tester.pumpAndSettle();

    expect(tester.takeException(), isNull);
    expect(find.text('TOQUE EM UM MARCO PARA COMEÇAR'), findsOneWidget);
    expect(find.text('Elden Ring'), findsWidgets);

    library.dispose();
  });

  testWidgets('oferta mostra o console ao lado da loja', (
    WidgetTester tester,
  ) async {
    const Game gameWithOffers = Game(
      id: 11,
      title: 'Hollow Knight',
      slug: 'hollow-knight',
      offers: <Offer>[
        Offer(
          id: 1,
          store: 'Loja PS5',
          url: 'https://ps5.example.com/hk',
          priceCents: 19990,
          platform: Platform(
            id: 1,
            name: 'PlayStation 5',
            manufacturer: 'Sony',
          ),
        ),
        Offer(
          id: 2,
          store: 'Loja Switch',
          url: 'https://switch.example.com/hk',
          priceCents: 24990,
          platform: Platform(
            id: 2,
            name: 'Nintendo Switch 2',
            manufacturer: 'Nintendo',
          ),
        ),
      ],
    );
    final _FakeLibraryController library = _FakeLibraryController(
      gameWithOffers,
    );

    await _openGameDetail(tester, gameWithOffers, library);

    expect(tester.takeException(), isNull);
    // O jogador sabe qual console esta em cada oferta sem abrir o link.
    expect(find.text('PLAYSTATION 5'), findsOneWidget);
    expect(find.text('NINTENDO SWITCH 2'), findsOneWidget);

    library.dispose();
  });
}

Future<void> _openGameDetail(
  WidgetTester tester,
  Game game,
  LibraryController library,
) async {
  await tester.pumpWidget(
    MaterialApp(
      theme: AppTheme.dark(),
      home: LibraryScope(
        controller: library,
        child: Builder(
          builder: (BuildContext context) => Scaffold(
            body: Center(
              child: FilledButton(
                onPressed: () => Navigator.of(context).push(
                  MaterialPageRoute<void>(
                    builder: (_) =>
                        GameDetailScreen(game: game, library: library),
                  ),
                ),
                child: const Text('Abrir jogo'),
              ),
            ),
          ),
        ),
      ),
    ),
  );
  await tester.tap(find.text('Abrir jogo'));
  await tester.pumpAndSettle();
}

LibraryEntry _makeEntry(Game game) {
  final DateTime now = DateTime(2026, 11, 26);
  return LibraryEntry(
    id: 1,
    game: game,
    status: GameStatus.wantToPlay,
    statusLabel: GameStatus.wantToPlay.label,
    progress: 0,
    platinumAchieved: false,
    createdAt: now,
    updatedAt: now,
  );
}

class _FakeLibraryController extends LibraryController {
  _FakeLibraryController(
    this.game, {
    List<LibraryEntry> initialEntries = const <LibraryEntry>[],
  }) : _entries = List<LibraryEntry>.of(initialEntries),
       super(LibraryRepository(ApiClient(baseUrl: 'http://127.0.0.1')));

  final Game game;
  final List<LibraryEntry> _entries;

  @override
  LibraryStatus get status => LibraryStatus.loaded;

  @override
  List<LibraryEntry> get entries => List<LibraryEntry>.unmodifiable(_entries);

  @override
  LibraryEntry? entryFor(int gameId) {
    for (final LibraryEntry entry in _entries) {
      if (entry.game.id == gameId) return entry;
    }
    return null;
  }

  @override
  bool containsGame(int gameId) => entryFor(gameId) != null;

  @override
  Future<LibraryEntry> add(
    int gameId, {
    GameStatus status = GameStatus.wantToPlay,
    bool purchased = false,
  }) async {
    final LibraryEntry entry = _makeEntry(game);
    _entries.insert(0, entry);
    notifyListeners();
    return entry;
  }
}
