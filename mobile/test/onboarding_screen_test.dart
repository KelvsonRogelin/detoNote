import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:gamehub_mobile/core/models/app_user.dart';
import 'package:gamehub_mobile/core/network/api_client.dart';
import 'package:gamehub_mobile/core/storage/token_storage.dart';
import 'package:gamehub_mobile/core/theme/app_theme.dart';
import 'package:gamehub_mobile/features/auth/data/auth_repository.dart';
import 'package:gamehub_mobile/features/auth/state/auth_controller.dart';
import 'package:gamehub_mobile/features/auth/state/auth_scope.dart';
import 'package:gamehub_mobile/features/onboarding/presentation/onboarding_screen.dart';

void main() {
  // Viewport alto: o conteudo do passo inteiro cabe sem depender de rolagem.
  void useTallViewport(WidgetTester tester) {
    tester.view.physicalSize = const Size(1200, 2600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.reset);
  }

  Future<void> pumpOnboarding(
    WidgetTester tester,
    _FakeAuthController auth, {
    VoidCallback? onClose,
  }) async {
    useTallViewport(tester);
    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: AuthScope(
          controller: auth,
          child: OnboardingScreen(onClose: onClose),
        ),
      ),
    );
    await tester.pumpAndSettle();
  }

  testWidgets('tutorial abre no primeiro passo e navega até o último', (
    WidgetTester tester,
  ) async {
    final _FakeAuthController auth = _FakeAuthController();
    await pumpOnboarding(tester, auth);

    expect(find.text('O que é o DetoNOTE'), findsOneWidget);
    expect(find.text('Passo 1 de 7'), findsOneWidget);

    // Avança pelos 6 primeiros passos até chegar no último.
    for (int i = 0; i < 6; i++) {
      await tester.tap(find.text('Avançar'));
      await tester.pumpAndSettle();
    }

    expect(find.text('Passo 7 de 7'), findsOneWidget);
    expect(find.text('Detonados e suporte'), findsOneWidget);
    expect(find.text('Começar a usar'), findsOneWidget);
    expect(tester.takeException(), isNull);

    auth.dispose();
  });

  testWidgets('usuário novo conclui o tutorial e ele é marcado na conta', (
    WidgetTester tester,
  ) async {
    final _FakeAuthController auth = _FakeAuthController();
    await pumpOnboarding(tester, auth);

    for (int i = 0; i < 6; i++) {
      await tester.tap(find.text('Avançar'));
      await tester.pumpAndSettle();
    }
    await tester.tap(find.text('Começar a usar'));
    await tester.pumpAndSettle();

    expect(auth.completeCalls, 1);
    auth.dispose();
  });

  testWidgets('pular também marca o tutorial como visto', (
    WidgetTester tester,
  ) async {
    final _FakeAuthController auth = _FakeAuthController();
    await pumpOnboarding(tester, auth);

    await tester.tap(find.text('Pular'));
    await tester.pumpAndSettle();

    expect(auth.completeCalls, 1);
    auth.dispose();
  });

  testWidgets('no modo de revisão fechar não regrava o marcador', (
    WidgetTester tester,
  ) async {
    final _FakeAuthController auth = _FakeAuthController();
    bool closed = false;
    await pumpOnboarding(tester, auth, onClose: () => closed = true);

    expect(find.text('Fechar'), findsOneWidget);
    expect(find.text('Pular'), findsNothing);

    await tester.tap(find.text('Fechar'));
    await tester.pumpAndSettle();

    expect(closed, isTrue);
    expect(auth.completeCalls, 0);
    auth.dispose();
  });
}

class _FakeAuthController extends AuthController {
  _FakeAuthController()
    : super(
        repository: AuthRepository(ApiClient(baseUrl: 'http://127.0.0.1')),
        storage: TokenStorage(),
      );

  int completeCalls = 0;

  @override
  AuthStatus get status => AuthStatus.authenticated;

  @override
  AppUser? get user => const AppUser(
        id: 1,
        name: 'Ana Jogadora',
        email: 'ana@example.com',
      );

  @override
  Future<void> completeOnboarding() async {
    completeCalls++;
  }
}
