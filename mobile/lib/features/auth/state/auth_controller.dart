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

/// Resultado da solicitacao de redefinicao exibido no dialogo de login.
class PasswordResetResult {
  const PasswordResetResult({this.errorMessage, this.resetUrl});

  /// Mensagem de erro da API; `null` quando a solicitacao foi aceita.
  final String? errorMessage;

  /// Link direto para trocar a senha. Só vem preenchido em desenvolvimento,
  /// quando o backend devolve o `reset_path` em vez de enviar por e-mail.
  final String? resetUrl;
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

  /// `true` quando ha sessao ativa de um usuario novo (tutorial pendente).
  bool get needsOnboarding =>
      _status == AuthStatus.authenticated && (_user?.needsOnboarding ?? false);

  /// `true` quando a conta logada ainda nao escolheu o username.
  bool get needsUsername =>
      _status == AuthStatus.authenticated && (_user?.needsUsername ?? false);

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
    required String username,
    required String email,
    required String password,
  }) {
    return _submit(
      () => _repository.register(
        name: name,
        username: username,
        email: email,
        password: password,
      ),
    );
  }

  /// Verifica a disponibilidade do username (feedback em tempo real).
  Future<UsernameAvailability> checkUsername(String username) =>
      _repository.checkUsername(username);

  /// Define o username da conta logada. Devolve `null` em caso de sucesso ou a
  /// mensagem de erro da API (ex.: username ja em uso).
  Future<String?> setUsername(String username) async {
    _busy = true;
    notifyListeners();
    try {
      _user = await _repository.setUsername(username);
      return null;
    } on ApiException catch (error) {
      return error.message;
    } finally {
      _busy = false;
      notifyListeners();
    }
  }

  Future<void> logout() => _clearSession();

  /// Marca o onboarding como visto e atualiza o usuario local.
  ///
  /// Chama a API apenas quando o tutorial ainda esta pendente; falhas de rede
  /// nao bloqueiam o app (o jogador pode rever depois pelo Perfil).
  Future<void> completeOnboarding() async {
    if (_user == null || !_user!.needsOnboarding) return;
    try {
      await _repository.markOnboardingSeen();
      _user = await _repository.currentUser();
    } on ApiException {
      // Sem conexao: libera o acesso e mantem a sessao atual.
    }
    notifyListeners();
  }

  /// Solicita a redefinicao de senha; devolve o erro apenas se a API falhar.
  ///
  /// Em desenvolvimento a API tambem devolve o link, que o dialogo exibe na
  /// tela para o usuario trocar a senha sem depender de e-mail.
  Future<PasswordResetResult> requestPasswordReset({
    required String email,
  }) async {
    _busy = true;
    notifyListeners();
    try {
      final String? resetUrl = await _repository.requestPasswordReset(
        email: email,
      );
      return PasswordResetResult(resetUrl: resetUrl);
    } on ApiException catch (error) {
      return PasswordResetResult(errorMessage: error.message);
    } finally {
      _busy = false;
      notifyListeners();
    }
  }

  /// Exclui a conta no servidor e limpa a sessão salva neste dispositivo.
  /// Devolve `null` em caso de sucesso ou a mensagem da API quando falha.
  Future<String?> deleteAccount() async {
    _busy = true;
    notifyListeners();
    try {
      await _repository.deleteAccount();
      await _clearSession();
      return null;
    } on ApiException catch (error) {
      return error.message;
    } finally {
      _busy = false;
      notifyListeners();
    }
  }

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
