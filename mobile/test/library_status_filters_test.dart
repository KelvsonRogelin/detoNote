import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:gamehub_mobile/core/models/catalog.dart';
import 'package:gamehub_mobile/core/models/library.dart';
import 'package:gamehub_mobile/core/network/api_client.dart';
import 'package:gamehub_mobile/core/theme/app_theme.dart';
import 'package:gamehub_mobile/features/library/data/library_repository.dart';
import 'package:gamehub_mobile/features/library/presentation/library_screen.dart';
import 'package:gamehub_mobile/features/library/state/library_controller.dart';
import 'package:gamehub_mobile/features/library/state/library_scope.dart';

void main() {
  testWidgets('chips Na fila e Abandonado filtram os jogos correspondentes', (
    WidgetTester tester,
  ) async {
    final _FakeLibraryController controller =
        _FakeLibraryController(<LibraryEntry>[
          _entry(1, 'Jogo na fila', GameStatus.backlog),
          _entry(2, 'Jogo abandonado', GameStatus.dropped),
          _entry(3, 'Jogo em andamento', GameStatus.playing),
        ]);

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: LibraryScope(
          controller: controller,
          child: const LibraryScreen(),
        ),
      ),
    );
    await tester.pumpAndSettle();

    final Finder backlogChip = find.widgetWithText(ChoiceChip, 'Na fila');
    await tester.ensureVisible(backlogChip);
    await tester.tap(backlogChip);
    await tester.pumpAndSettle();

    expect(find.text('Jogo na fila'), findsOneWidget);
    expect(find.text('Jogo abandonado'), findsNothing);
    expect(find.text('Jogo em andamento'), findsNothing);

    final Finder droppedChip = find.widgetWithText(ChoiceChip, 'Abandonado');
    await tester.ensureVisible(droppedChip);
    await tester.tap(droppedChip);
    await tester.pumpAndSettle();

    expect(find.text('Jogo abandonado'), findsOneWidget);
    expect(find.text('Jogo na fila'), findsNothing);
    expect(find.text('Jogo em andamento'), findsNothing);
    expect(tester.takeException(), isNull);

    controller.dispose();
  });
}

LibraryEntry _entry(int id, String title, GameStatus status) {
  final DateTime now = DateTime(2026, 11, 26);
  return LibraryEntry(
    id: id,
    game: Game(id: id, title: title, slug: 'game-$id'),
    status: status,
    statusLabel: status.label,
    progress: 0,
    platinumAchieved: false,
    createdAt: now,
    updatedAt: now,
  );
}

class _FakeLibraryController extends LibraryController {
  _FakeLibraryController(this._testEntries)
    : super(LibraryRepository(ApiClient(baseUrl: 'http://127.0.0.1')));

  final List<LibraryEntry> _testEntries;
  GameStatus? _selectedStatus;

  @override
  LibraryStatus get status => LibraryStatus.loaded;

  @override
  List<LibraryEntry> get entries => _testEntries;

  @override
  LibraryFilter get filter => LibraryFilter(status: _selectedStatus);

  @override
  GameStatus? get statusFilter => _selectedStatus;

  @override
  List<LibraryEntry> get visibleEntries => _testEntries
      .where(
        (LibraryEntry entry) =>
            _selectedStatus == null || entry.status == _selectedStatus,
      )
      .toList(growable: false);

  @override
  void setStatusFilter(GameStatus? status) {
    _selectedStatus = status;
    notifyListeners();
  }
}
