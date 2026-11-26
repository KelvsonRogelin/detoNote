import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:gamehub_mobile/core/models/app_user.dart';
import 'package:gamehub_mobile/core/network/api_client.dart';
import 'package:gamehub_mobile/core/theme/app_theme.dart';
import 'package:gamehub_mobile/core/storage/token_storage.dart';
import 'package:gamehub_mobile/features/auth/data/auth_repository.dart';
import 'package:gamehub_mobile/features/auth/presentation/login_screen.dart';
import 'package:gamehub_mobile/features/auth/state/auth_controller.dart';
import 'package:gamehub_mobile/features/auth/state/auth_scope.dart';

void main() {
  testWidgets('cancelar o esqueci minha senha não chama a API', (
    WidgetTester tester,
  ) async {
    final _FakeAuthController auth = _FakeAuthController();
    await _openLogin(tester, auth);

    await tester.tap(find.text('Esqueci minha senha'));
    await tester.pumpAndSettle();
    expect(
      find.textContaining('Informe o e-mail da sua conta'),
      findsOneWidget,
    );

    await tester.tap(find.text('Cancelar'));
    await tester.pumpAndSettle();

    expect(auth.requestCount, 0);
    auth.dispose();
  });

  testWidgets('solicitar link mostra resposta genérica de confirmação', (
    WidgetTester tester,
  ) async {
    final _FakeAuthController auth = _FakeAuthController();
    await _openLogin(tester, auth);

    await tester.tap(find.text('Esqueci minha senha'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField).last, 'ana@example.com');
    await tester.tap(find.text('Enviar link'));
    await tester.pumpAndSettle();

    expect(auth.requestCount, 1);
    expect(auth.requestedEmail, 'ana@example.com');
    expect(find.textContaining('Se o e-mail estiver cadastrado'), findsOneWidget);
    expect(find.text('Fechar'), findsOneWidget);
    auth.dispose();
  });

  testWidgets('mostra o link na tela quando a API devolve o reset_path', (
    WidgetTester tester,
  ) async {
    final _FakeAuthController auth = _FakeAuthController()
      ..resetUrl = 'http://localhost/redefinir-senha?token=abc123';
    await _openLogin(tester, auth);

    await tester.tap(find.text('Esqueci minha senha'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField).last, 'ana@example.com');
    await tester.tap(find.text('Enviar link'));
    await tester.pumpAndSettle();

    expect(find.text('Definir nova senha agora'), findsOneWidget);
    auth.dispose();
  });
}

Future<void> _openLogin(
  WidgetTester tester,
  _FakeAuthController auth,
) async {
  await tester.pumpWidget(
    MaterialApp(
      theme: AppTheme.dark(),
      home: AuthScope(controller: auth, child: const LoginScreen()),
    ),
  );
  final Finder forgotButton = find.text('Esqueci minha senha');
  await tester.ensureVisible(forgotButton);
}

class _FakeAuthController extends AuthController {
  _FakeAuthController()
    : super(
        repository: AuthRepository(ApiClient(baseUrl: 'http://127.0.0.1')),
        storage: TokenStorage(),
      );

  int requestCount = 0;
  String? requestedEmail;
  String? resetUrl;

  @override
  AuthStatus get status => AuthStatus.unauthenticated;

  @override
  AppUser? get user => null;

  @override
  bool get busy => false;

  @override
  Future<PasswordResetResult> requestPasswordReset({
    required String email,
  }) async {
    requestCount++;
    requestedEmail = email;
    return PasswordResetResult(resetUrl: resetUrl);
  }
}
