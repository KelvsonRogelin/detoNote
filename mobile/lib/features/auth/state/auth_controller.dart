import 'package:flutter/foundation.dart';

import '../../../core/models/app_user.dart';
import '../../../core/network/api_exception.dart';
import '../../../core/storage/token_storage.dart';
import '../data/auth_repository.dart';

enum AuthStatus {
  /// Verificando se existe uma sessao salva.
  checking,
  authenticated,
  unauthenticated,
}

/// Estado de autenticacao do app (ChangeNotifier: sem dependencia externa).
class AuthController extends ChangeNotifier {
  AuthController({
    required AuthRepository repository,
    required TokenStorage storage,
  }) : _repository = repository,
       _storage = storage;

  final AuthRepository _repository;
  final TokenStorage _storage;

  AuthStatus _status = AuthStatus.checking;
  AppUser? _user;
  String? _errorMessage;
  bool _busy = false;

  AuthStatus get status => _status;
  AppUser? get user => _user;
  String? get errorMessage => _errorMessage;
  bool get busy => _busy;

  /// Le o token salvo e valida com a API ao abrir o app.
  Future<void> bootstrap() async {
    final String? token = await _storage.readToken();
    if (token == null || token.isEmpty) {
      _status = AuthStatus.unauthenticated;
      notifyListeners();
      return;
    }

    _repository.token = token;
    try {
      _user = await _repository.currentUser();
      _status = AuthStatus.authenticated;
    } on ApiException {
      // Token invalido/expirado ou servidor fora do ar: volta para o login.
      await _clearSession();
      return;
    }
    notifyListeners();
  }

  Future<bool> login({required String email, required String password}) {
    return _submit(() => _repository.login(email: email, password: password));
  }

  Future<bool> register({
    required String name,
    required String email,
    required String password,
  }) {
    return _submit(
      () => _repository.register(name: name, email: email, password: password),
    );
  }

  Future<void> logout() => _clearSession();

  /// Troca a senha do jogador logado. Devolve `null` quando da certo ou a
  /// mensagem de erro da API para exibir na tela.
  Future<String?> changePassword({
    required String currentPassword,
    required String newPassword,
  }) async {
    _busy = true;
    notifyListeners();
    try {
      await _repository.changePassword(
        currentPassword: currentPassword,
        newPassword: newPassword,
      );
      return null;
    } on ApiException catch (error) {
      return error.message;
    } finally {
      _busy = false;
      notifyListeners();
    }
  }

  void clearError() {
    if (_errorMessage == null) return;
    _errorMessage = null;
    notifyListeners();
  }

  Future<bool> _submit(Future<AuthSession> Function() action) async {
    _busy = true;
    _errorMessage = null;
    notifyListeners();

    try {
      final AuthSession session = await action();
      await _storage.saveToken(session.accessToken);
      _repository.token = session.accessToken;
      _user = session.user;
      _status = AuthStatus.authenticated;
      return true;
    } on ApiException catch (error) {
      _errorMessage = error.message;
      return false;
    } finally {
      _busy = false;
      notifyListeners();
    }
  }

  Future<void> _clearSession() async {
    await _storage.clearToken();
    _repository.token = null;
    _user = null;
    _errorMessage = null;
    _status = AuthStatus.unauthenticated;
    notifyListeners();
  }
}
