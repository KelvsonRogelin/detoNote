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
    expect(find.text('Vamos te perguntar todos os dias às 19:00.'), findsOneWidget);
    expect(find.text('19:00'), findsOneWidget);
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
  );
}

class _FakeChallengeController extends ChallengeController {
  _FakeChallengeController({required List<Challenge> challenges, Checkin? checkin})
      : _challenges = challenges,
        _checkin = checkin ?? Checkin.empty,
        super(ChallengeRepository(ApiClient(baseUrl: 'http://127.0.0.1')));

  final List<Challenge> _challenges;
  Checkin _checkin;
  int checkinCalls = 0;

  @override
  ChallengeLoadStatus get status => ChallengeLoadStatus.loaded;

  @override
  List<Challenge> get challenges => _challenges;

  @override
  List<Challenge> get visibleChallenges => _challenges;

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
}
