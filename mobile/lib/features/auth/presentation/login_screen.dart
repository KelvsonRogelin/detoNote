import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/theme/gh_shape.dart';
import '../../../shared/widgets/detonote_mark.dart';
import '../../../shared/widgets/gh_text_field.dart';
import '../state/auth_controller.dart';
import '../state/auth_scope.dart';

/// Tela de entrada: alterna entre login e criacao de conta.
class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final TextEditingController _name = TextEditingController();
  final TextEditingController _email = TextEditingController();
  final TextEditingController _password = TextEditingController();

  bool _registerMode = false;
  bool _obscurePassword = true;

  String? _nameError;
  String? _emailError;
  String? _passwordError;

  @override
  void dispose() {
    _name.dispose();
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  void _toggleMode() {
    AuthScope.of(context).clearError();
    setState(() {
      _registerMode = !_registerMode;
      _nameError = null;
      _emailError = null;
      _passwordError = null;
    });
  }

  /// Validacao local antes de chamar a API. Retorna `true` se estiver ok.
  bool _validate() {
    final String name = _name.text.trim();
    final String email = _email.text.trim();
    final String password = _password.text;

    setState(() {
      _nameError = _registerMode && name.length < 2 ? 'Informe ao menos 2 caracteres.' : null;
      _emailError = (!email.contains('@') || email.length < 5)
          ? 'Informe um e-mail válido.'
          : null;
      _passwordError =
          password.length < 8 ? 'A senha precisa ter ao menos 8 caracteres.' : null;
    });

    return _nameError == null && _emailError == null && _passwordError == null;
  }

  Future<void> _submit() async {
    final AuthController auth = AuthScope.of(context);
    FocusScope.of(context).unfocus();
    if (!_validate()) return;

    if (_registerMode) {
      await auth.register(name: _name.text, email: _email.text, password: _password.text);
    } else {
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
