import '../../../core/models/app_user.dart';
import '../../../core/network/api_client.dart';

/// Sessao devolvida por login/cadastro.
class AuthSession {
  const AuthSession({required this.accessToken, required this.user});

  final String accessToken;
  final AppUser user;
}

/// Acesso aos endpoints `/auth/*` da API.
class AuthRepository {
  AuthRepository(this._api);

  final ApiClient _api;

  /// Token usado nas proximas requisicoes. `null` limpa a sessao.
  set token(String? value) => _api.token = value;

  Future<AuthSession> login({
    required String email,
    required String password,
  }) async {
    final Map<String, dynamic> json = await _api.post(
      '/auth/login',
      body: <String, dynamic>{'email': email.trim(), 'password': password},
    );
    return _toSession(json);
  }

  Future<AuthSession> register({
    required String name,
    required String email,
    required String password,
  }) async {
    final Map<String, dynamic> json = await _api.post(
      '/auth/register',
      body: <String, dynamic>{
        'name': name.trim(),
        'email': email.trim(),
        'password': password,
      },
    );
    return _toSession(json);
  }

  Future<AppUser> currentUser() async {
    return AppUser.fromJson(await _api.get('/auth/me'));
  }

  /// Troca a senha da conta logada (exige a senha atual).
  Future<void> changePassword({
    required String currentPassword,
    required String newPassword,
  }) async {
    await _api.post(
      '/auth/password',
      body: <String, dynamic>{
        'current_password': currentPassword,
        'new_password': newPassword,
      },
    );
  }

  /// Solicita a redefinicao de senha.
  ///
  /// Devolve a URL completa do link quando a API informar `reset_path` (usado
  /// em desenvolvimento para exibir o link na tela) ou `null` quando o link
  /// seria entregue apenas por e-mail.
  Future<String?> requestPasswordReset({required String email}) async {
    final Map<String, dynamic> json = await _api.post(
      '/auth/password/forgot',
      body: <String, dynamic>{'email': email.trim()},
    );
    final Object? path = json['reset_path'];
    if (path is! String || path.isEmpty) return null;
    return Uri.parse(_api.baseUrl).resolve(path).toString();
  }

  /// Exclui permanentemente a conta autenticada.
  Future<void> deleteAccount() async {
    await _api.delete('/auth/me');
  }

  /// Marca o onboarding como concluido na conta (sincroniza web + app).
  Future<void> markOnboardingSeen() async {
    await _api.post('/auth/onboarding');
  }

  AuthSession _toSession(Map<String, dynamic> json) {
    return AuthSession(
      accessToken: json['access_token'] as String,
      user: AppUser.fromJson(json['user'] as Map<String, dynamic>),
    );
  }
}
