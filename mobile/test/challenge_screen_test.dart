import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:gamehub_mobile/core/models/challenge.dart';
import 'package:gamehub_mobile/core/network/api_client.dart';
import 'package:gamehub_mobile/core/theme/app_theme.dart';
import 'package:gamehub_mobile/features/challenge/data/challenge_repository.dart';
import 'package:gamehub_mobile/features/challenge/presentation/challenge_screen.dart';
import 'package:gamehub_mobile/features/challenge/state/challenge_controller.dart';

void main() {
  // Viewport alto: a lista inteira cabe, sem depender de rolagem.
  void useTallViewport(WidgetTester tester) {
    tester.view.physicalSize = const Size(1200, 2800);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.reset);
  }

  testWidgets('desafios mostram check-in, progresso e o botão de jogar hoje', (
    WidgetTester tester,
  ) async {
    useTallViewport(tester);
    final _FakeChallengeController controller = _FakeChallengeController(
      challenges: <Challenge>[
        _challenge(
          id: 1,
          title: 'Zerar 4 jogos em 1 mês',
          target: 4,
          completed: 1,
          status: ChallengeStatus.active,
        ),
      ],
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: ChallengeScreen(controller: controller),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Você jogou hoje?'), findsOneWidget);
    expect(find.text('Marcar que joguei hoje'), findsOneWidget);
    expect(find.text('Zerar 4 jogos em 1 mês'), findsOneWidget);
    expect(find.text('1 de 4 zerados'), findsOneWidget);
    expect(tester.takeException(), isNull);

    controller.dispose();
  });

  testWidgets('marcar que joguei hoje registra o check-in e some o botão', (
    WidgetTester tester,
  ) async {
    useTallViewport(tester);
    final _FakeChallengeController controller = _FakeChallengeController(
      challenges: const <Challenge>[],
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: ChallengeScreen(controller: controller),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Marcar que joguei hoje'));
    await tester.pumpAndSettle();

    expect(controller.checkinCalls, 1);
    expect(find.text('Joguei hoje'), findsOneWidget);
    expect(tester.takeException(), isNull);

    controller.dispose();
  });

  testWidgets('lembrete ligado mostra o horário diário escolhido', (
    WidgetTester tester,
  ) async {
    SharedPreferences.setMockInitialValues(<String, Object>{
      'challenge_reminder_enabled': true,
      'challenge_reminder_hour': 19,
      'challenge_reminder_minute': 0,
    });
    useTallViewport(tester);
    final _FakeChallengeController controller = _FakeChallengeController(
      challenges: const <Challenge>[],
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: ChallengeScreen(controller: controller),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Lembrete diário'), findsOneWidget);
    expect(
      find.text('Vamos te perguntar todos os dias às 19:00.'),
      findsOneWidget,
    );
    expect(find.text('19:00'), findsOneWidget);
    expect(tester.takeException(), isNull);

    controller.dispose();
  });

  testWidgets('desafio com jogos fixados lista o estado de cada jogo', (
    WidgetTester tester,
  ) async {
    useTallViewport(tester);
    final _FakeChallengeController controller = _FakeChallengeController(
      challenges: <Challenge>[
        _challenge(
          id: 2,
          title: 'Zerar 2 jogos em 1 mês',
          target: 2,
          completed: 1,
          status: ChallengeStatus.active,
          games: const <ChallengeGame>[
            ChallengeGame(
              gameId: 10,
              title: 'The Last of Us',
              completed: false,
            ),
            ChallengeGame(
              gameId: 11,
              title: 'God of War Ragnarök',
              completed: true,
            ),
          ],
        ),
      ],
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: ChallengeScreen(controller: controller),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('The Last of Us'), findsOneWidget);
    expect(find.text('God of War Ragnarök'), findsOneWidget);
    expect(tester.takeException(), isNull);

    controller.dispose();
  });

  testWidgets('convite pendente mostra quem convidou e aceitar/recusar', (
    WidgetTester tester,
  ) async {
    useTallViewport(tester);
    final _FakeChallengeController controller = _FakeChallengeController(
      challenges: const <Challenge>[],
      invites: <ChallengeInvite>[
        _invite(
          id: 7,
          title: 'Zerar 3 jogos em 1 mês',
          target: 3,
          ownerName: 'bruno',
        ),
      ],
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: ChallengeScreen(controller: controller),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('CONVITES DE DESAFIO'), findsOneWidget);
    expect(find.text('bruno'), findsOneWidget);
    expect(find.text('Zerar 3 jogos em 1 mês'), findsOneWidget);
    expect(find.text('Aceitar'), findsOneWidget);
    expect(find.text('Recusar'), findsOneWidget);

    await tester.tap(find.text('Aceitar'));
    await tester.pumpAndSettle();

    expect(controller.acceptCalls, 1);
    expect(tester.takeException(), isNull);

    controller.dispose();
  });

  testWidgets('recusar um convite chama a acao do controller', (
    WidgetTester tester,
  ) async {
    useTallViewport(tester);
    final _FakeChallengeController controller = _FakeChallengeController(
      challenges: const <Challenge>[],
      invites: <ChallengeInvite>[
        _invite(
          id: 8,
          title: 'Zerar 2 jogos em 1 mês',
          target: 2,
          ownerName: 'ana',
        ),
      ],
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: ChallengeScreen(controller: controller),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Recusar'));
    await tester.pumpAndSettle();

    expect(controller.declineCalls, 1);
    expect(tester.takeException(), isNull);

    controller.dispose();
  });

  testWidgets('dono vê o botão Compartilhar e a lista de convidados', (
    WidgetTester tester,
  ) async {
    useTallViewport(tester);
    final _FakeChallengeController controller = _FakeChallengeController(
      challenges: <Challenge>[
        _challenge(
          id: 3,
          title: 'Zerar 4 jogos em 1 mês',
          target: 4,
          completed: 0,
          status: ChallengeStatus.active,
          shares: <ChallengeShare>[
            _share(
              id: 1,
              userId: 2,
              name: 'bruno',
              status: ChallengeShareStatus.pending,
            ),
          ],
        ),
      ],
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: ChallengeScreen(controller: controller),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Compartilhar'), findsOneWidget);
    expect(find.text('CONVIDADOS'), findsOneWidget);
    expect(find.text('bruno'), findsOneWidget);
    expect(find.text('Sair do desafio'), findsNothing);
    expect(tester.takeException(), isNull);

    controller.dispose();
  });

  testWidgets('participante vê placar lado a lado e o botão Sair do desafio', (
    WidgetTester tester,
  ) async {
    useTallViewport(tester);
    final _FakeChallengeController controller = _FakeChallengeController(
      challenges: <Challenge>[
        _challenge(
          id: 4,
          title: 'Zerar 4 jogos em 1 mês',
          target: 4,
          completed: 2,
          status: ChallengeStatus.active,
          isOwner: false,
          ownerName: 'ana',
          participants: const <ChallengeParticipant>[
            ChallengeParticipant(
              rank: 1,
              userId: 1,
              name: 'ana',
              isOwner: true,
              isMe: false,
              completedCount: 3,
              targetCount: 4,
              progressPercent: 75,
              status: ChallengeStatus.active,
              statusLabel: 'Em andamento',
            ),
            ChallengeParticipant(
              rank: 2,
              userId: 2,
              name: 'bruno',
              isOwner: false,
              isMe: true,
              completedCount: 2,
              targetCount: 4,
              progressPercent: 50,
              status: ChallengeStatus.active,
              statusLabel: 'Em andamento',
            ),
          ],
        ),
      ],
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: ChallengeScreen(controller: controller),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Compartilhado por ana'), findsOneWidget);
    expect(find.text('PLACAR DO DESAFIO'), findsOneWidget);
    expect(find.text('1º'), findsOneWidget);
    expect(find.text('2º'), findsOneWidget);
    expect(find.text('ana'), findsOneWidget);
    expect(find.text('bruno (você)'), findsOneWidget);
    expect(find.text('3 de 4'), findsOneWidget);
    expect(find.text('2 de 4'), findsOneWidget);
    expect(find.text('Sair do desafio'), findsOneWidget);
    expect(find.text('Compartilhar'), findsNothing);
    expect(tester.takeException(), isNull);

    controller.dispose();
  });
}

Challenge _challenge({
  required int id,
  required String title,
  required int target,
  required int completed,
  required ChallengeStatus status,
  List<ChallengeGame> games = const <ChallengeGame>[],
  bool isOwner = true,
  String ownerName = '',
  List<ChallengeParticipant> participants = const <ChallengeParticipant>[],
  List<ChallengeShare> shares = const <ChallengeShare>[],
}) {
  final DateTime start = DateTime(2026, 11, 1);
  final DateTime end = DateTime(2026, 11, 30);
  final int percent = target == 0 ? 0 : ((completed / target) * 100).round();
  return Challenge(
    id: id,
    title: title,
    targetCount: target,
    completedCount: completed,
    remainingCount: target - completed,
    progressPercent: percent,
    startDate: start,
    endDate: end,
    periodDays: 30,
    daysLeft: 3,
    status: status,
    statusLabel: status.label,
    createdAt: start,
    isOwner: isOwner,
    ownerName: ownerName,
    games: games,
    participants: participants,
    shares: shares,
  );
}

ChallengeInvite _invite({
  required int id,
  required String title,
  required int target,
  required String ownerName,
}) {
  return ChallengeInvite(
    id: id,
    challengeId: id + 100,
    title: title,
    targetCount: target,
    startDate: DateTime(2026, 11, 1),
    endDate: DateTime(2026, 11, 30),
    ownerName: ownerName,
    createdAt: DateTime(2026, 11, 1),
  );
}

ChallengeShare _share({
  required int id,
  required int userId,
  required String name,
  required ChallengeShareStatus status,
}) {
  return ChallengeShare(
    id: id,
    userId: userId,
    name: name,
    status: status,
    statusLabel: status.label,
    createdAt: DateTime(2026, 11, 1),
  );
}

class _FakeChallengeController extends ChallengeController {
  _FakeChallengeController({
    required List<Challenge> challenges,
    Checkin? checkin,
    List<ChallengeInvite> invites = const <ChallengeInvite>[],
  }) : _challenges = challenges,
       _checkin = checkin ?? Checkin.empty,
       _invites = invites,
       super(ChallengeRepository(ApiClient(baseUrl: 'http://127.0.0.1')));

  final List<Challenge> _challenges;
  Checkin _checkin;
  final List<ChallengeInvite> _invites;
  int checkinCalls = 0;
  int acceptCalls = 0;
  int declineCalls = 0;

  @override
  ChallengeLoadStatus get status => ChallengeLoadStatus.loaded;

  @override
  List<Challenge> get challenges => _challenges;

  @override
  List<Challenge> get visibleChallenges => _challenges;

  @override
  List<ChallengeInvite> get invites => _invites;

  @override
  Checkin get checkin => _checkin;

  @override
  String? get errorMessage => null;

  @override
  Future<void> refresh() async {}

  @override
  Future<void> checkinToday() async {
    checkinCalls++;
    _checkin = const Checkin(checkedToday: true, streak: 3, totalDays: 10);
    notifyListeners();
  }

  @override
  Future<void> acceptInvite(ChallengeInvite invite) async {
    acceptCalls++;
  }

  @override
  Future<void> declineInvite(ChallengeInvite invite) async {
    declineCalls++;
  }
}
