import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:gamehub_mobile/core/models/app_user.dart';
import 'package:gamehub_mobile/core/models/catalog.dart';
import 'package:gamehub_mobile/core/models/challenge.dart';
import 'package:gamehub_mobile/core/models/library.dart';
import 'package:gamehub_mobile/core/network/api_client.dart';
import 'package:gamehub_mobile/core/storage/token_storage.dart';
import 'package:gamehub_mobile/core/theme/app_theme.dart';
import 'package:gamehub_mobile/features/auth/data/auth_repository.dart';
import 'package:gamehub_mobile/features/auth/state/auth_controller.dart';
import 'package:gamehub_mobile/features/auth/state/auth_scope.dart';
import 'package:gamehub_mobile/features/challenge/data/challenge_repository.dart';
import 'package:gamehub_mobile/features/challenge/state/challenge_controller.dart';
import 'package:gamehub_mobile/features/home/presentation/home_screen.dart';
import 'package:gamehub_mobile/features/library/data/library_repository.dart';
import 'package:gamehub_mobile/features/library/state/library_controller.dart';
import 'package:gamehub_mobile/features/library/state/library_scope.dart';

void main() {
  testWidgets('home mostra saudacao e resumo da biblioteca do jogador', (
    WidgetTester tester,
  ) async {
    final _FakeAuthController auth = _FakeAuthController();
    final _FakeLibraryController library = _FakeLibraryController(<LibraryEntry>[
      _entry(id: 1, title: 'Hades', status: GameStatus.playing, progress: 50),
      _entry(id: 2, title: 'Celeste', status: GameStatus.wantToPlay),
      _entry(id: 3, title: 'Hollow Knight', status: GameStatus.completed, progress: 100),
    ]);
    final _FakeChallengeController challenge = _FakeChallengeController();

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: AuthScope(
          controller: auth,
          child: LibraryScope(
            controller: library,
            child: HomeScreen(
              onOpenCatalog: () {},
              onOpenLibrary: () {},
              challenge: challenge,
              onOpenChallenges: () {},
            ),
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Olá, Ana'), findsOneWidget);
    expect(find.text('NA BIBLIOTECA'), findsOneWidget);
    expect(find.text('EM ANDAMENTO'), findsWidgets);
    expect(find.text('DESAFIOS'), findsOneWidget);
    expect(find.text('Hades'), findsOneWidget);
    await tester.scrollUntilVisible(
      find.text('Celeste'),
      240,
      scrollable: find.byType(Scrollable).first,
    );
    expect(find.text('Celeste'), findsOneWidget);
    expect(find.text('Seu resumo aparece aqui'), findsNothing);
    expect(tester.takeException(), isNull);

    auth.dispose();
    library.dispose();
    challenge.dispose();
  });
}

LibraryEntry _entry({
  required int id,
  required String title,
  required GameStatus status,
  int progress = 0,
}) {
  final DateTime now = DateTime(2026, 11, 21);
  return LibraryEntry(
    id: id,
    game: Game(id: id, title: title, slug: title.toLowerCase().replaceAll(' ', '-')),
    status: status,
    statusLabel: status.label,
    progress: progress,
    platinumAchieved: false,
    createdAt: now,
    updatedAt: now,
  );
}

class _FakeAuthController extends AuthController {
  _FakeAuthController()
      : super(
          repository: AuthRepository(ApiClient(baseUrl: 'http://127.0.0.1')),
          storage: TokenStorage(),
        );

  @override
  AppUser? get user => const AppUser(id: 1, name: 'Ana Jogadora', email: 'ana@example.com');

  @override
  AuthStatus get status => AuthStatus.authenticated;
}

class _FakeLibraryController extends LibraryController {
  _FakeLibraryController(this._testEntries)
      : super(LibraryRepository(ApiClient(baseUrl: 'http://127.0.0.1')));

  final List<LibraryEntry> _testEntries;

  @override
  LibraryStatus get status => LibraryStatus.loaded;

  @override
  List<LibraryEntry> get entries => _testEntries;

  @override
  String? get errorMessage => null;

  @override
  Future<void> refresh() async {}
}

class _FakeChallengeController extends ChallengeController {
  _FakeChallengeController()
      : super(ChallengeRepository(ApiClient(baseUrl: 'http://127.0.0.1')));

  @override
  ChallengeLoadStatus get status => ChallengeLoadStatus.loaded;

  @override
  List<Challenge> get challenges => const <Challenge>[];

  @override
  Checkin get checkin => Checkin.empty;

  @override
  String? get errorMessage => null;

  @override
  Future<void> refresh() async {}
}
