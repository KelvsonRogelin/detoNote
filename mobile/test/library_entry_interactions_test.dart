import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:gamehub_mobile/core/models/catalog.dart';
import 'package:gamehub_mobile/core/models/library.dart';
import 'package:gamehub_mobile/core/network/api_client.dart';
import 'package:gamehub_mobile/core/theme/app_theme.dart';
import 'package:gamehub_mobile/features/explore/presentation/game_card.dart';
import 'package:gamehub_mobile/features/library/data/library_repository.dart';
import 'package:gamehub_mobile/features/library/presentation/library_entry_sheet.dart';
import 'package:gamehub_mobile/features/library/state/library_controller.dart';

void main() {
  testWidgets('botao do catalogo remove um jogo ja adicionado', (WidgetTester tester) async {
    bool removed = false;
    const Game game = Game(id: 10, title: 'Elden Ring', slug: 'elden-ring', genre: 'RPG');

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: Scaffold(
          body: GameCard(
            game: game,
            isInLibrary: true,
            onAdd: () {},
            onRemove: () => removed = true,
          ),
        ),
      ),
    );

    await tester.tap(find.byTooltip('Remover da biblioteca'));
    expect(removed, isTrue);
  });

  testWidgets('marco de progresso inicia o jogo direto da lista de desejo',
      (WidgetTester tester) async {
    final LibraryEntry entry = LibraryEntry(
      id: 1,
      game: const Game(
        id: 10,
        title: 'Elden Ring',
        slug: 'elden-ring',
        genre: 'RPG',
        offers: <Offer>[
          Offer(
            id: 1,
            store: 'Loja parceira',
            url: 'https://example.com/elden-ring',
            priceCents: 9990,
            platform: Platform(id: 1, name: 'PlayStation 5'),
          ),
        ],
      ),
      status: GameStatus.wantToPlay,
      statusLabel: 'Quero jogar',
      progress: 0,
      platinumAchieved: false,
      createdAt: DateTime(2026, 1, 1),
      updatedAt: DateTime(2026, 1, 2),
    );
    final LibraryController controller = LibraryController(
      LibraryRepository(ApiClient(baseUrl: 'http://127.0.0.1:1')),
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: Scaffold(
          body: Builder(
            builder: (BuildContext context) => Center(
              child: FilledButton(
                onPressed: () => showLibraryEntrySheet(context, controller, entry),
                child: const Text('abrir'),
              ),
            ),
          ),
        ),
      ),
    );
    await tester.tap(find.text('abrir'));
    await tester.pumpAndSettle();

    expect(tester.takeException(), isNull);
    expect(find.text('TOQUE EM UM MARCO PARA COMEÇAR'), findsOneWidget);
    expect(find.text('ONDE COMPRAR'), findsOneWidget);
    expect(find.text('Loja parceira'), findsOneWidget);
    expect(find.text('PLAYSTATION 5'), findsOneWidget);
    expect(find.text(r'R$ 99,90'), findsOneWidget);
    expect(find.text('Comprar'), findsOneWidget);

    await tester.tap(find.text('METADE'));
    await tester.pumpAndSettle();

    expect(tester.takeException(), isNull);
    expect(find.text('Jogando'), findsOneWidget);
    expect(find.text('METADE · 50% CONCLUÍDO'), findsOneWidget);
    // Os links de compra agora ficam visiveis em qualquer status ate o jogo ser
    // marcado como comprado.
    expect(find.text('ONDE COMPRAR'), findsOneWidget);
    expect(find.text('Comprar'), findsOneWidget);

    controller.dispose();
  });

  testWidgets('marcar comprado esconde os links e desmarcar reexibe',
      (WidgetTester tester) async {
    final LibraryEntry entry = LibraryEntry(
      id: 1,
      game: const Game(
        id: 10,
        title: 'Elden Ring',
        slug: 'elden-ring',
        genre: 'RPG',
        offers: <Offer>[
          Offer(
            id: 1,
            store: 'Loja parceira',
            url: 'https://example.com/elden-ring',
            priceCents: 9990,
          ),
        ],
      ),
      status: GameStatus.playing,
      statusLabel: 'Jogando',
      progress: 50,
      platinumAchieved: false,
      createdAt: DateTime(2026, 1, 1),
      updatedAt: DateTime(2026, 1, 2),
    );
    final LibraryController controller = LibraryController(
      LibraryRepository(ApiClient(baseUrl: 'http://127.0.0.1:1')),
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: Scaffold(
          body: Builder(
            builder: (BuildContext context) => Center(
              child: FilledButton(
                onPressed: () => showLibraryEntrySheet(context, controller, entry),
                child: const Text('abrir'),
              ),
            ),
          ),
        ),
      ),
    );
    await tester.tap(find.text('abrir'));
    await tester.pumpAndSettle();

    // Estado inicial: os links de compra aparecem mesmo em "Jogando".
    expect(find.text('ONDE COMPRAR'), findsOneWidget);
    expect(find.text('Comprar'), findsOneWidget);

    // Marcar "Comprado" remove os links.
    await tester.ensureVisible(find.text('Comprado'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Comprado'));
    await tester.pumpAndSettle();
    expect(find.text('ONDE COMPRAR'), findsOneWidget);
    expect(find.text('Comprar'), findsNothing);
    expect(find.text('Loja parceira'), findsNothing);

    // Desmarcar reexibe os links.
    await tester.ensureVisible(find.text('Comprado'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Comprado'));
    await tester.pumpAndSettle();
    expect(find.text('Comprar'), findsOneWidget);
    expect(find.text('Loja parceira'), findsOneWidget);

    controller.dispose();
  });

  testWidgets('marcar comprado move a lista de desejo para a fila',
      (WidgetTester tester) async {
    final LibraryEntry entry = LibraryEntry(
      id: 1,
      game: const Game(
        id: 10,
        title: 'Elden Ring',
        slug: 'elden-ring',
        genre: 'RPG',
      ),
      status: GameStatus.wantToPlay,
      statusLabel: 'Quero jogar',
      progress: 0,
      platinumAchieved: false,
      createdAt: DateTime(2026, 1, 1),
      updatedAt: DateTime(2026, 1, 2),
    );
    final LibraryController controller = LibraryController(
      LibraryRepository(ApiClient(baseUrl: 'http://127.0.0.1:1')),
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: Scaffold(
          body: Builder(
            builder: (BuildContext context) => Center(
              child: FilledButton(
                onPressed: () => showLibraryEntrySheet(context, controller, entry),
                child: const Text('abrir'),
              ),
            ),
          ),
        ),
      ),
    );
    await tester.tap(find.text('abrir'));
    await tester.pumpAndSettle();

    expect(find.text('Quero jogar'), findsOneWidget);

    await tester.ensureVisible(find.text('Comprado'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Comprado'));
    await tester.pumpAndSettle();

    // Sai da lista de desejo e entra na fila automaticamente.
    expect(find.text('Na fila'), findsOneWidget);
    expect(find.text('Quero jogar'), findsNothing);
    expect(find.text('TOQUE EM UM MARCO PARA COMEÇAR'), findsNothing);

    controller.dispose();
  });
}
