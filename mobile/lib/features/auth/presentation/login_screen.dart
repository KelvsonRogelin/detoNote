import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/theme/gh_shape.dart';
import '../../../shared/widgets/detonote_mark.dart';
import '../../../shared/widgets/gh_text_field.dart';
import '../state/auth_controller.dart';
import '../state/auth_scope.dart';

/// Chave usada para guardar as credenciais no "Lembrar-me".
const String _rememberKey = 'detonote.remember_credentials';

/// Formato do username: 3 a 30 caracteres, começa com letra e aceita letras
/// (maiúsculas ou minúsculas), números, ponto e underline.
final RegExp _usernamePattern = RegExp(r'^[A-Za-z][A-Za-z0-9._]{1,28}[A-Za-z0-9]$');

/// Tela de entrada: alterna entre login e criacao de conta.
class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final TextEditingController _name = TextEditingController();
  final TextEditingController _username = TextEditingController();
  final TextEditingController _email = TextEditingController();
  final TextEditingController _password = TextEditingController();

  bool _registerMode = false;
  bool _obscurePassword = true;
  bool _remember = false;

  String? _nameError;
  String? _usernameError;
  String? _emailError;
  String? _passwordError;

  @override
  void initState() {
    super.initState();
    _loadRemembered();
  }

  /// Carrega e-mail e senha salvos pelo "Lembrar-me" (se houver).
  Future<void> _loadRemembered() async {
    final SharedPreferences prefs = await SharedPreferences.getInstance();
    final String? email = prefs.getString('$_rememberKey.email');
    final String? password = prefs.getString('$_rememberKey.password');
    if (email != null && email.isNotEmpty) {
      _email.text = email;
      if (password != null) _password.text = password;
      if (mounted) setState(() => _remember = true);
    }
  }

  /// Salva ou limpa as credenciais conforme o estado do checkbox.
  Future<void> _persistRemember() async {
    final SharedPreferences prefs = await SharedPreferences.getInstance();
    if (_remember) {
      await prefs.setString('$_rememberKey.email', _email.text.trim());
      await prefs.setString('$_rememberKey.password', _password.text);
    } else {
      await prefs.remove('$_rememberKey.email');
      await prefs.remove('$_rememberKey.password');
    }
  }

  @override
  void dispose() {
    _name.dispose();
    _username.dispose();
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  void _toggleMode() {
    AuthScope.of(context).clearError();
    setState(() {
      _registerMode = !_registerMode;
      _nameError = null;
      _usernameError = null;
      _emailError = null;
      _passwordError = null;
    });
  }

  /// Validacao local antes de chamar a API. Retorna `true` se estiver ok.
  bool _validate() {
    final String name = _name.text.trim();
    final String username = _username.text.trim();
    final String email = _email.text.trim();
    final String password = _password.text;

    setState(() {
      _nameError = _registerMode && name.length < 2 ? 'Informe ao menos 2 caracteres.' : null;
      _usernameError = !_registerMode
          ? null
          : (_usernamePattern.hasMatch(username)
                ? null
                : 'Use de 3 a 30 caracteres, começando com uma letra.');
      _emailError = (!email.contains('@') || email.length < 5)
          ? 'Informe um e-mail válido.'
          : null;
      _passwordError =
          password.length < 8 ? 'A senha precisa ter ao menos 8 caracteres.' : null;
    });

    return _nameError == null &&
        _usernameError == null &&
        _emailError == null &&
        _passwordError == null;
  }

  Future<void> _submit() async {
    final AuthController auth = AuthScope.of(context);
    FocusScope.of(context).unfocus();
    if (!_validate()) return;

    if (_registerMode) {
      await auth.register(
        name: _name.text,
        username: _username.text,
        email: _email.text,
        password: _password.text,
      );
    } else {
      // "Lembrar-me": guarda ou limpa e-mail/senha antes de tentar o login.
      await _persistRemember();
      await auth.login(email: _email.text, password: _password.text);
    }
    // Sucesso: o _AuthGate troca a tela. Erro: exibido via auth.errorMessage.
  }

  @override
  Widget build(BuildContext context) {
    final AuthController auth = AuthScope.of(context);

    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 32),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: AutofillGroup(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: <Widget>[
                    const Center(child: DetoNoteMark(width: 200)),
                    const SizedBox(height: 20),
                    Text(
                      'DetoNOTE',
                      textAlign: TextAlign.center,
                      style: TextStyle(
                        color: AppColors.textPrimary,
                        fontSize: 24,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    const SizedBox(height: 6),
                    Text(
                      _registerMode
                          ? 'Crie sua conta para montar sua biblioteca.'
                          : 'Entre para continuar sua jornada.',
                      textAlign: TextAlign.center,
                      style: TextStyle(color: AppColors.textMuted, fontSize: 13),
                    ),
                    const SizedBox(height: 28),
                    if (_registerMode) ...<Widget>[
                      GhTextField(
                        label: 'Nome',
                        hint: 'Como quer ser chamado',
                        controller: _name,
                        enabled: !auth.busy,
                        textInputAction: TextInputAction.next,
                        autofillHints: const <String>[AutofillHints.name],
                        errorText: _nameError,
                      ),
                      const SizedBox(height: 16),
                      GhTextField(
                        label: 'Username',
                        hint: 'seu.username',
                        controller: _username,
                        enabled: !auth.busy,
                        textInputAction: TextInputAction.next,
                        errorText: _usernameError,
                      ),
                      const SizedBox(height: 6),
                      Text(
                        'Seu identificador público: amigos vão te adicionar por '
                        'ele. Letras, números, ponto e underline.',
                        style: TextStyle(
                          color: AppColors.textMuted,
                          fontSize: 11,
                          height: 1.4,
                        ),
                      ),
                      const SizedBox(height: 16),
                    ],
                    GhTextField(
                      label: 'E-mail',
                      hint: 'voce@exemplo.com',
                      controller: _email,
                      enabled: !auth.busy,
                      keyboardType: TextInputType.emailAddress,
                      textInputAction: TextInputAction.next,
                      autofillHints: const <String>[AutofillHints.email],
                      errorText: _emailError,
                    ),
                    const SizedBox(height: 16),
                    Stack(
                      children: <Widget>[
                        GhTextField(
                          label: 'Senha',
                          hint: 'Mínimo de 8 caracteres',
                          controller: _password,
                          enabled: !auth.busy,
                          obscureText: _obscurePassword,
                          textInputAction: TextInputAction.done,
                          autofillHints: const <String>[AutofillHints.password],
                          errorText: _passwordError,
                          onSubmitted: (_) => _submit(),
                        ),
                        Positioned(
                          right: 4,
                          top: 22,
                          child: IconButton(
                            onPressed: () =>
                                setState(() => _obscurePassword = !_obscurePassword),
                            icon: Icon(
                              _obscurePassword
                                  ? Icons.visibility_outlined
                                  : Icons.visibility_off_outlined,
                              size: 20,
                              color: AppColors.textMuted,
                            ),
                            tooltip: _obscurePassword ? 'Mostrar senha' : 'Ocultar senha',
                          ),
                        ),
                      ],
                    ),
                    if (!_registerMode) ...<Widget>[
                      const SizedBox(height: 12),
                      Row(
                        children: <Widget>[
                          Checkbox(
                            value: _remember,
                            onChanged: auth.busy
                                ? null
                                : (bool? v) => setState(() => _remember = v ?? false),
                            activeColor: AppColors.brand,
                            shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(4),
                            ),
                            visualDensity: VisualDensity.compact,
                            materialTapTargetSize: MaterialTapTargetSize.shrinkWrap,
                          ),
                          const SizedBox(width: 4),
                          GestureDetector(
                            onTap: auth.busy
                                ? null
                                : () => setState(() => _remember = !_remember),
                            child: Text(
                              'Lembrar-me',
                              style: TextStyle(
                                color: AppColors.textMuted,
                                fontSize: 13,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ],
                    if (auth.errorMessage != null) ...<Widget>[
                      const SizedBox(height: 16),
                      _ErrorBanner(message: auth.errorMessage!),
                    ],
                    const SizedBox(height: 24),
                    _PrimaryButton(
                      label: _registerMode ? 'Criar conta' : 'Entrar',
                      busy: auth.busy,
                      onPressed: auth.busy ? null : _submit,
                    ),
                    if (!_registerMode) ...<Widget>[
                      const SizedBox(height: 4),
                      TextButton(
                        onPressed: auth.busy
                            ? null
                            : () => showDialog<void>(
                                context: context,
                                builder: (_) => _ForgotPasswordDialog(
                                  auth: auth,
                                  initialEmail: _email.text.trim(),
                                ),
                              ),
                        child: const Text('Esqueci minha senha'),
                      ),
                    ],
                    const SizedBox(height: 12),
                    TextButton(
                      onPressed: auth.busy ? null : _toggleMode,
                      child: Text(
                        _registerMode
                            ? 'Já tenho conta — entrar'
                            : 'Não tenho conta — criar agora',
                        style: TextStyle(color: AppColors.brandSoft, fontSize: 13),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _ForgotPasswordDialog extends StatefulWidget {
  const _ForgotPasswordDialog({
    required this.auth,
    required this.initialEmail,
  });

  final AuthController auth;
  final String initialEmail;

  @override
  State<_ForgotPasswordDialog> createState() => _ForgotPasswordDialogState();
}

class _ForgotPasswordDialogState extends State<_ForgotPasswordDialog> {
  late final TextEditingController _email = TextEditingController(
    text: widget.initialEmail,
  );
  bool _busy = false;
  bool _sent = false;
  String? _error;
  String? _resetUrl;

  @override
  void dispose() {
    _email.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    final String email = _email.text.trim();
    if (!email.contains('@') || email.length < 5) {
      setState(() => _error = 'Informe um e-mail válido.');
      return;
    }

    setState(() {
      _busy = true;
      _error = null;
    });
    final PasswordResetResult result = await widget.auth.requestPasswordReset(
      email: email,
    );
    if (!mounted) return;
    setState(() {
      _busy = false;
      _sent = result.errorMessage == null;
      _error = result.errorMessage;
      _resetUrl = result.resetUrl;
    });
  }

  /// Abre o link de redefinicao no navegador (ambiente de desenvolvimento).
  Future<void> _openResetLink() async {
    final String? url = _resetUrl;
    if (url == null) return;
    final Uri uri = Uri.parse(url);
    if (!await launchUrl(uri, mode: LaunchMode.externalApplication)) {
      if (!mounted) return;
      setState(() => _error = 'Não foi possível abrir o link de redefinição.');
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      backgroundColor: AppColors.surface,
      shape: GhShapes.card(border: AppColors.border),
      title: Text(
        'Esqueci minha senha',
        style: TextStyle(
          color: AppColors.textPrimary,
          fontSize: 17,
          fontWeight: FontWeight.w600,
        ),
      ),
      content: _sent
          ? Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Text(
                  'Se o e-mail estiver cadastrado, enviaremos um link de '
                  'redefinição. Confira também a caixa de spam.',
                  style: TextStyle(
                    color: AppColors.textMuted,
                    fontSize: 14,
                    height: 1.4,
                  ),
                ),
                if (_resetUrl != null) ...<Widget>[
                  const SizedBox(height: 12),
                  Text(
                    'Ambiente de desenvolvimento — abra o link para definir '
                    'a nova senha agora:',
                    style: TextStyle(
                      color: AppColors.textMuted,
                      fontSize: 13,
                      height: 1.4,
                    ),
                  ),
                  const SizedBox(height: 4),
                  TextButton(
                    onPressed: _openResetLink,
                    child: Text(
                      'Definir nova senha agora',
                      style: TextStyle(color: AppColors.brandSoft),
                    ),
                  ),
                ],
              ],
            )
          : Column(
              mainAxisSize: MainAxisSize.min,
              children: <Widget>[
                Text(
                  'Informe o e-mail da sua conta para receber um link '
                  'temporário de redefinição.',
                  style: TextStyle(
                    color: AppColors.textMuted,
                    fontSize: 14,
                    height: 1.4,
                  ),
                ),
                const SizedBox(height: 16),
                GhTextField(
                  label: 'E-mail',
                  controller: _email,
                  enabled: !_busy,
                  keyboardType: TextInputType.emailAddress,
                  textInputAction: TextInputAction.done,
                  autofillHints: const <String>[AutofillHints.email],
                  errorText: _error,
                  onSubmitted: (_) => _send(),
                ),
              ],
            ),
      actions: <Widget>[
        if (!_sent)
          TextButton(
            onPressed: _busy ? null : () => Navigator.of(context).pop(),
            child: Text(
              'Cancelar',
              style: TextStyle(color: AppColors.textMuted),
            ),
          ),
        FilledButton(
          onPressed: _busy
              ? null
              : _sent
              ? () => Navigator.of(context).pop()
              : _send,
          style: FilledButton.styleFrom(
            backgroundColor: AppColors.brand,
            foregroundColor: AppColors.onBrand,
            shape: GhShapes.small(),
          ),
          child: _busy
              ? SizedBox(
                  width: 18,
                  height: 18,
                  child: CircularProgressIndicator(
                    strokeWidth: 2,
                    color: AppColors.onBrand,
                  ),
                )
              : Text(_sent ? 'Fechar' : 'Enviar link'),
        ),
      ],
    );
  }
}

class _PrimaryButton extends StatelessWidget {
  const _PrimaryButton({required this.label, required this.busy, this.onPressed});

  final String label;
  final bool busy;
  final VoidCallback? onPressed;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: 50,
      child: FilledButton(
        onPressed: onPressed,
        style: FilledButton.styleFrom(
          backgroundColor: AppColors.brand,
          foregroundColor: AppColors.onBrand,
          shape: GhShapes.small(),
        ),
        child: busy
            ? SizedBox(
                width: 20,
                height: 20,
                child: CircularProgressIndicator(strokeWidth: 2.2, color: AppColors.onBrand),
              )
            : Text(
                label,
                style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w600),
              ),
      ),
    );
  }
}

class _ErrorBanner extends StatelessWidget {
  const _ErrorBanner({required this.message});

  final String message;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
      decoration: ShapeDecoration(
        color: AppColors.danger.withValues(alpha: 0.12),
        shape: GhShapes.small(border: AppColors.danger.withValues(alpha: 0.35)),
      ),
      child: Row(
        children: <Widget>[
          Icon(Icons.error_outline, color: AppColors.danger, size: 18),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              message,
              style: TextStyle(color: AppColors.danger, fontSize: 13, height: 1.3),
            ),
          ),
        ],
      ),
    );
  }
}
