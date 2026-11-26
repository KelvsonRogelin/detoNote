import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:gamehub_mobile/core/models/app_user.dart';
import 'package:gamehub_mobile/core/network/api_client.dart';
import 'package:gamehub_mobile/core/theme/app_theme.dart';
import 'package:gamehub_mobile/core/theme/theme_controller.dart';
import 'package:gamehub_mobile/core/storage/token_storage.dart';
import 'package:gamehub_mobile/features/auth/data/auth_repository.dart';
import 'package:gamehub_mobile/features/auth/state/auth_controller.dart';
import 'package:gamehub_mobile/features/auth/state/auth_scope.dart';
import 'package:gamehub_mobile/features/profile/presentation/profile_screen.dart';

void main() {
  testWidgets('cancelar mantém a conta e não chama a exclusão', (
    WidgetTester tester,
  ) async {
    final _FakeAuthController auth = _FakeAuthController();
    final ThemeController theme = ThemeController();

    await _openProfile(tester, auth, theme);
    await _openDeleteDialog(tester);

    expect(find.text('Excluir conta permanentemente?'), findsOneWidget);
    expect(
      find.textContaining('terá que criar uma nova conta'),
      findsOneWidget,
    );
    await tester.tap(find.text('Cancelar'));
    await tester.pumpAndSettle();

    expect(auth.deleteCalls, 0);
    auth.dispose();
    theme.dispose();
  });

  testWidgets('confirmar exclusão chama a ação da conta', (
    WidgetTester tester,
  ) async {
    final _FakeAuthController auth = _FakeAuthController();
    final ThemeController theme = ThemeController();

    await _openProfile(tester, auth, theme);
    await _openDeleteDialog(tester);
    await tester.tap(find.text('Confirmar exclusão'));
    await tester.pumpAndSettle();

    expect(auth.deleteCalls, 1);
    auth.dispose();
    theme.dispose();
  });
}

Future<void> _openProfile(
  WidgetTester tester,
  _FakeAuthController auth,
  ThemeController theme,
) async {
  tester.view.physicalSize = const Size(800, 1200);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.resetPhysicalSize);

  await tester.pumpWidget(
    MaterialApp(
      theme: AppTheme.dark(),
      home: AuthScope(
        controller: auth,
        child: ThemeScope(controller: theme, child: const ProfileScreen()),
      ),
    ),
  );
}

Future<void> _openDeleteDialog(WidgetTester tester) async {
  final Finder deleteButton = find.text('Excluir minha conta');
  await tester.scrollUntilVisible(
    deleteButton,
    300,
    scrollable: find.byType(Scrollable).first,
  );
  await tester.tap(deleteButton);
  await tester.pumpAndSettle();
}

class _FakeAuthController extends AuthController {
  _FakeAuthController()
    : super(
        repository: AuthRepository(ApiClient(baseUrl: 'http://127.0.0.1')),
        storage: TokenStorage(),
      );

  int deleteCalls = 0;

  @override
  AuthStatus get status => AuthStatus.authenticated;

  @override
  AppUser? get user =>
      const AppUser(id: 1, name: 'Ana Jogadora', email: 'ana@example.com');

  @override
  bool get busy => false;

  @override
  Future<String?> deleteAccount() async {
    deleteCalls++;
    return null;
  }
}
