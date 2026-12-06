import 'dart:async';

import 'package:flutter/material.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/gh_shape.dart';
import '../../../shared/widgets/gh_text_field.dart';
import '../data/auth_repository.dart';
import '../state/auth_controller.dart';
import '../state/auth_scope.dart';

/// Formato do username: 3 a 30 caracteres, começa com letra e aceita letras
/// (maiúsculas ou minúsculas), números, ponto e underline.
final RegExp _usernamePattern = RegExp(r'^[A-Za-z][A-Za-z0-9._]{1,28}[A-Za-z0-9]$');

/// Tela bloqueante para contas antigas escolherem o username.
///
/// Contas criadas antes deste campo existir continuam entrando com e-mail e
/// senha, mas precisam definir o identificador público — usado para adicionar
/// e pesquisar amigos — antes de usar o app.
class ChooseUsernameScreen extends StatefulWidget {
  const ChooseUsernameScreen({super.key});

  @override
  State<ChooseUsernameScreen> createState() => _ChooseUsernameScreenState();
}

class _ChooseUsernameScreenState extends State<ChooseUsernameScreen> {
  final TextEditingController _username = TextEditingController();
  Timer? _debounce;

  String? _error;
  String? _hint;
  bool _checking = false;
  bool _submitting = false;

  @override
  void dispose() {
    _debounce?.cancel();
    _username.dispose();
    super.dispose();
  }

  void _onChanged(String value) {
    _debounce?.cancel();
    final String username = value.trim();
    setState(() {
      _hint = null;
      _error = null;
    });
    if (!_usernamePattern.hasMatch(username)) return;
    // Espera o jogador parar de digitar antes de consultar a API.
    _debounce = Timer(const Duration(milliseconds: 400), () => _check(username));
  }

  Future<void> _check(String username) async {
    final AuthController auth = AuthScope.of(context);
    setState(() => _checking = true);
    try {
      final UsernameAvailability result = await auth.checkUsername(username);
      if (!mounted) return;
      setState(() {
        _checking = false;
        if (result.available) {
          _hint = '@$username está disponível.';
          _error = null;
        } else {
          _hint = null;
          _error = result.message ?? 'Este username não pode ser usado.';
        }
      });
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() {
        _checking = false;
        _error = error.message;
      });
    }
  }

  Future<void> _submit() async {
    final AuthController auth = AuthScope.of(context);
    FocusScope.of(context).unfocus();
    final String username = _username.text.trim();
    if (!_usernamePattern.hasMatch(username)) {
      setState(
        () => _error = 'Use de 3 a 30 caracteres, começando com uma letra.',
      );
      return;
    }

    setState(() {
      _submitting = true;
      _error = null;
    });
    final String? failure = await auth.setUsername(username);
    if (!mounted) return;
    setState(() {
      _submitting = false;
      _error = failure;
      if (failure == null) _hint = null;
    });
    // Sucesso: o _AuthGate reage ao username e abre o app.
  }

  @override
  Widget build(BuildContext context) {
    final AuthController auth = AuthScope.of(context);
    final bool busy = _submitting || auth.busy;

    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 32),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: <Widget>[
                  Container(
                    width: 64,
                    height: 64,
                    alignment: Alignment.center,
                    decoration: ShapeDecoration(
                      color: AppColors.brand.withValues(alpha: 0.16),
                      shape: GhShapes.card(border: AppColors.brand.withValues(alpha: 0.4)),
                    ),
                    child: Icon(Icons.alternate_email, color: AppColors.brandSoft, size: 28),
                  ),
                  const SizedBox(height: 20),
                  Text(
                    'Escolha seu username',
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      color: AppColors.textPrimary,
                      fontSize: 22,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: 10),
                  Text(
                    'Agora o DetoNOTE usa um username para você adicionar e ser '
                    'adicionado por amigos. O e-mail continua pessoal e não '
                    'aparece para ninguém.',
                    textAlign: TextAlign.center,
                    style: TextStyle(color: AppColors.textMuted, fontSize: 13, height: 1.5),
                  ),
                  const SizedBox(height: 28),
                  GhTextField(
                    label: 'Username',
                    hint: 'seu.username',
                    controller: _username,
                    enabled: !busy,
                    textInputAction: TextInputAction.done,
                    errorText: _error,
                    onChanged: _onChanged,
                    onSubmitted: (_) => _submit(),
                  ),
                  const SizedBox(height: 6),
                  if (_checking)
                    Text(
                      'Verificando disponibilidade...',
                      style: TextStyle(color: AppColors.textMuted, fontSize: 11),
                    )
                  else if (_hint != null)
                    Text(
                      _hint!,
                      style: TextStyle(color: AppColors.success, fontSize: 11),
                    )
                  else
                    Text(
                      'De 3 a 30 caracteres. Começa com letra e aceita letras '
                      '(maiúsculas ou minúsculas), números, ponto e underline.',
                      style: TextStyle(
                        color: AppColors.textMuted,
                        fontSize: 11,
                        height: 1.4,
                      ),
                    ),
                  const SizedBox(height: 24),
                  SizedBox(
                    height: 50,
                    child: FilledButton(
                      onPressed: busy ? null : _submit,
                      style: FilledButton.styleFrom(
                        backgroundColor: AppColors.brand,
                        foregroundColor: AppColors.onBrand,
                        shape: GhShapes.small(),
                      ),
                      child: busy
                          ? SizedBox(
                              width: 20,
                              height: 20,
                              child: CircularProgressIndicator(
                                strokeWidth: 2.2,
                                color: AppColors.onBrand,
                              ),
                            )
                          : const Text(
                              'Confirmar username',
                              style: TextStyle(
                                fontSize: 15,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                    ),
                  ),
                  const SizedBox(height: 8),
                  TextButton(
                    onPressed: busy ? null : () => auth.logout(),
                    child: Text(
                      'Sair da conta',
                      style: TextStyle(color: AppColors.textMuted, fontSize: 13),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
