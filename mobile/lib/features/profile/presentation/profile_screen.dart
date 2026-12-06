import 'package:flutter/material.dart';

import '../../../core/models/app_user.dart';
import '../../../core/models/support.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/gh_shape.dart';
import '../../../core/theme/theme_controller.dart';
import '../../../shared/widgets/back_to_home_button.dart';
import '../../../shared/widgets/gh_text_field.dart';
import '../../auth/state/auth_controller.dart';
import '../../auth/state/auth_scope.dart';
import '../../onboarding/presentation/onboarding_screen.dart';
import '../../support/presentation/support_screen.dart';

/// Aba "Perfil": dados do usuario, preferencia de tema e saida da conta.
class ProfileScreen extends StatelessWidget {
  const ProfileScreen({super.key, this.onBack});

  /// Seta de voltar para a Home (a aba de perfil fica fora da Home).
  final VoidCallback? onBack;

  @override
  Widget build(BuildContext context) {
    final AuthController auth = AuthScope.of(context);
    final AppUser? user = auth.user;

    return Scaffold(
      appBar: AppBar(
        leading: onBack == null ? null : BackToHomeButton(onPressed: onBack!),
        title: const Text('Perfil'),
      ),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(20, 8, 20, 24),
        children: <Widget>[
          _UserCard(user: user),
          const SizedBox(height: 16),
          _InfoTile(
            icon: Icons.alternate_email,
            label: 'E-mail',
            value: user?.email ?? '—',
          ),
          const SizedBox(height: 24),
          _ChangePasswordTile(auth: auth),
          const SizedBox(height: 24),
          const _TutorialSection(),
          const SizedBox(height: 24),
          const _ThemeSelector(),
          const SizedBox(height: 24),
          const _SupportSection(),
          const SizedBox(height: 24),
          SizedBox(
            height: 48,
            child: OutlinedButton.icon(
              onPressed: auth.busy ? null : () => auth.logout(),
              icon: const Icon(Icons.logout, size: 18),
              label: const Text('Sair da conta'),
              style: OutlinedButton.styleFrom(
                foregroundColor: AppColors.danger,
                side: BorderSide(
                  color: AppColors.danger.withValues(alpha: 0.5),
                ),
                shape: GhShapes.small(
                  border: AppColors.danger.withValues(alpha: 0.5),
                ),
              ),
            ),
          ),
          const SizedBox(height: 12),
          _DeleteAccountTile(auth: auth),
        ],
      ),
    );
  }
}

class _DeleteAccountTile extends StatelessWidget {
  const _DeleteAccountTile({required this.auth});

  final AuthController auth;

  Future<void> _confirm(BuildContext context) async {
    final bool? confirmed = await showDialog<bool>(
      context: context,
      builder: (BuildContext context) => AlertDialog(
        backgroundColor: AppColors.surface,
        shape: GhShapes.card(border: AppColors.danger.withValues(alpha: 0.5)),
        title: Text(
          'Excluir conta permanentemente?',
          style: TextStyle(
            color: AppColors.danger,
            fontSize: 17,
            fontWeight: FontWeight.w600,
          ),
        ),
        content: Text(
          'Sua conta, biblioteca, avaliações, progresso e chamados de suporte '
          'com anexos serão apagados e não poderão ser recuperados. '
          'Para voltar a usar o DetoNOTE, você terá que criar uma nova conta.',
          style: TextStyle(
            color: AppColors.textMuted,
            fontSize: 14,
            height: 1.4,
          ),
        ),
        actions: <Widget>[
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: Text(
              'Cancelar',
              style: TextStyle(color: AppColors.textMuted),
            ),
          ),
          FilledButton(
            onPressed: () => Navigator.of(context).pop(true),
            style: FilledButton.styleFrom(
              backgroundColor: AppColors.danger,
              foregroundColor: Colors.white,
              shape: GhShapes.small(),
            ),
            child: const Text('Confirmar exclusão'),
          ),
        ],
      ),
    );
    if (confirmed != true || !context.mounted) return;

    final String? error = await auth.deleteAccount();
    if (error != null && context.mounted) {
      ScaffoldMessenger.of(context)
        ..hideCurrentSnackBar()
        ..showSnackBar(SnackBar(content: Text(error)));
    }
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: ShapeDecoration(
        color: AppColors.danger.withValues(alpha: 0.06),
        shape: GhShapes.card(border: AppColors.danger.withValues(alpha: 0.35)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Text(
            'Excluir conta',
            style: TextStyle(
              color: AppColors.danger,
              fontSize: 14,
              fontWeight: FontWeight.w600,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            'A exclusão é permanente. Para voltar, será necessário criar uma nova conta.',
            style: TextStyle(
              color: AppColors.textMuted,
              fontSize: 12,
              height: 1.4,
            ),
          ),
          const SizedBox(height: 12),
          SizedBox(
            width: double.infinity,
            child: OutlinedButton.icon(
              onPressed: auth.busy ? null : () => _confirm(context),
              icon: const Icon(Icons.delete_forever_outlined, size: 18),
              label: const Text('Excluir minha conta'),
              style: OutlinedButton.styleFrom(
                foregroundColor: AppColors.danger,
                side: BorderSide(
                  color: AppColors.danger.withValues(alpha: 0.5),
                ),
                shape: GhShapes.small(
                  border: AppColors.danger.withValues(alpha: 0.5),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Atalho para trocar a senha da conta logada.
class _ChangePasswordTile extends StatelessWidget {
  const _ChangePasswordTile({required this.auth});

  final AuthController auth;

  Future<void> _open(BuildContext context) async {
    final bool? changed = await showDialog<bool>(
      context: context,
      builder: (BuildContext _) => _ChangePasswordDialog(auth: auth),
    );
    if (!context.mounted || changed != true) return;
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Senha alterada com sucesso.')),
    );
  }

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: () => _open(context),
      behavior: HitTestBehavior.opaque,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
        decoration: ShapeDecoration(
          color: AppColors.surface,
          shape: GhShapes.card(border: AppColors.border),
        ),
        child: Row(
          children: <Widget>[
            Icon(Icons.lock_outline, size: 18, color: AppColors.textMuted),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Text(
                    'SEGURANÇA',
                    style: GhFonts.labelStyle(
                      color: AppColors.textMuted,
                      size: 10,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    'Alterar senha',
                    style: TextStyle(
                      color: AppColors.textPrimary,
                      fontSize: 14,
                    ),
                  ),
                ],
              ),
            ),
            Icon(Icons.chevron_right, size: 20, color: AppColors.textMuted),
          ],
        ),
      ),
    );
  }
}

/// Dialogo de troca de senha: exige a senha atual e confirma a nova.
class _ChangePasswordDialog extends StatefulWidget {
  const _ChangePasswordDialog({required this.auth});

  final AuthController auth;

  @override
  State<_ChangePasswordDialog> createState() => _ChangePasswordDialogState();
}

class _ChangePasswordDialogState extends State<_ChangePasswordDialog> {
  final TextEditingController _current = TextEditingController();
  final TextEditingController _next = TextEditingController();
  final TextEditingController _confirm = TextEditingController();

  String? _error;
  bool _busy = false;

  @override
  void dispose() {
    _current.dispose();
    _next.dispose();
    _confirm.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final String next = _next.text;

    if (_current.text.isEmpty) {
      setState(() => _error = 'Informe a senha atual.');
      return;
    }
    if (next.length < 8) {
      setState(
        () => _error = 'A nova senha precisa ter ao menos 8 caracteres.',
      );
      return;
    }
    if (next != _confirm.text) {
      setState(() => _error = 'A confirmação não corresponde à nova senha.');
      return;
    }

    setState(() {
      _busy = true;
      _error = null;
    });
    final String? failure = await widget.auth.changePassword(
      currentPassword: _current.text,
      newPassword: next,
    );
    if (!mounted) return;

    if (failure != null) {
      setState(() {
        _busy = false;
        _error = failure;
      });
      return;
    }
    Navigator.of(context).pop(true);
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      backgroundColor: AppColors.surface,
      shape: GhShapes.card(border: AppColors.border),
      title: Text(
        'Alterar senha',
        style: TextStyle(
          color: AppColors.textPrimary,
          fontSize: 17,
          fontWeight: FontWeight.w600,
        ),
      ),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: <Widget>[
            GhTextField(
              label: 'Senha atual',
              controller: _current,
              enabled: !_busy,
              obscureText: true,
              textInputAction: TextInputAction.next,
              autofillHints: const <String>[AutofillHints.password],
            ),
            const SizedBox(height: 16),
            GhTextField(
              label: 'Nova senha',
              hint: 'Mínimo de 8 caracteres',
              controller: _next,
              enabled: !_busy,
              obscureText: true,
              textInputAction: TextInputAction.next,
              autofillHints: const <String>[AutofillHints.newPassword],
            ),
            const SizedBox(height: 16),
            GhTextField(
              label: 'Confirmar nova senha',
              controller: _confirm,
              enabled: !_busy,
              obscureText: true,
              textInputAction: TextInputAction.done,
              onSubmitted: (_) => _submit(),
            ),
            if (_error != null) ...<Widget>[
              const SizedBox(height: 14),
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Icon(Icons.error_outline, color: AppColors.danger, size: 18),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      _error!,
                      style: TextStyle(
                        color: AppColors.danger,
                        fontSize: 13,
                        height: 1.3,
                      ),
                    ),
                  ),
                ],
              ),
            ],
          ],
        ),
      ),
      actions: <Widget>[
        TextButton(
          onPressed: _busy ? null : () => Navigator.of(context).pop(false),
          child: Text('Cancelar', style: TextStyle(color: AppColors.textMuted)),
        ),
        FilledButton(
          onPressed: _busy ? null : _submit,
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
              : const Text('Salvar'),
        ),
      ],
    );
  }
}

/// Seletor de tema: Sistema, Claro ou Escuro (lembra a escolha do jogador).
class _ThemeSelector extends StatelessWidget {
  const _ThemeSelector();

  @override
  Widget build(BuildContext context) {
    final ThemeController theme = ThemeScope.of(context);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: <Widget>[
        Text('TEMA', style: GhFonts.labelStyle(color: AppColors.textMuted)),
        const SizedBox(height: 8),
        Container(
          padding: const EdgeInsets.all(6),
          decoration: ShapeDecoration(
            color: AppColors.surface,
            shape: GhShapes.card(border: AppColors.border),
          ),
          child: Row(
            children: <Widget>[
              _ThemeOption(
                label: 'Sistema',
                icon: Icons.brightness_auto_outlined,
                selected: theme.mode == ThemeMode.system,
                onTap: () => theme.setMode(ThemeMode.system),
              ),
              _ThemeOption(
                label: 'Claro',
                icon: Icons.light_mode_outlined,
                selected: theme.mode == ThemeMode.light,
                onTap: () => theme.setMode(ThemeMode.light),
              ),
              _ThemeOption(
                label: 'Escuro',
                icon: Icons.dark_mode_outlined,
                selected: theme.mode == ThemeMode.dark,
                onTap: () => theme.setMode(ThemeMode.dark),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

class _ThemeOption extends StatelessWidget {
  const _ThemeOption({
    required this.label,
    required this.icon,
    required this.selected,
    required this.onTap,
  });

  final String label;
  final IconData icon;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: GestureDetector(
        onTap: onTap,
        behavior: HitTestBehavior.opaque,
        child: Container(
          padding: const EdgeInsets.symmetric(vertical: 10),
          decoration: ShapeDecoration(
            color: selected
                ? AppColors.brand.withValues(alpha: 0.16)
                : Colors.transparent,
            shape: GhShapes.small(
              border: selected ? AppColors.brand : Colors.transparent,
            ),
          ),
          child: Column(
            children: <Widget>[
              Icon(
                icon,
                size: 18,
                color: selected ? AppColors.brandSoft : AppColors.textMuted,
              ),
              const SizedBox(height: 4),
              Text(
                label.toUpperCase(),
                style: GhFonts.labelStyle(
                  color: selected ? AppColors.textPrimary : AppColors.textMuted,
                  size: 11,
                  spacing: 0.6,
                  weight: FontWeight.w600,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _UserCard extends StatelessWidget {
  const _UserCard({required this.user});

  final AppUser? user;

  @override
  Widget build(BuildContext context) {
    final String? handle = user?.username;
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: ShapeDecoration(
        color: AppColors.surface,
        shape: GhShapes.card(border: AppColors.border),
      ),
      child: Row(
        children: <Widget>[
          Container(
            width: 56,
            height: 56,
            alignment: Alignment.center,
            decoration: ShapeDecoration(
              gradient: LinearGradient(
                colors: <Color>[AppColors.brand, AppColors.brandDeep],
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
              ),
              shape: GhShapes.small(),
            ),
            child: Text(
              user?.initials ?? '?',
              style: GhFonts.labelStyle(
                color: AppColors.onBrand,
                size: 20,
                weight: FontWeight.w700,
              ),
            ),
          ),
          const SizedBox(width: 16),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Text(
                  user?.name ?? 'Jogador',
                  style: TextStyle(
                    color: AppColors.textPrimary,
                    fontSize: 16,
                    fontWeight: FontWeight.w600,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  (handle == null || handle.isEmpty)
                      ? 'Conta DetoNOTE'
                      : '@$handle',
                  style: TextStyle(color: AppColors.textMuted, fontSize: 12),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _InfoTile extends StatelessWidget {
  const _InfoTile({
    required this.icon,
    required this.label,
    required this.value,
  });

  final IconData icon;
  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      decoration: ShapeDecoration(
        color: AppColors.surface,
        shape: GhShapes.card(border: AppColors.border),
      ),
      child: Row(
        children: <Widget>[
          Icon(icon, size: 18, color: AppColors.textMuted),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Text(
                  label.toUpperCase(),
                  style: GhFonts.labelStyle(
                    color: AppColors.textMuted,
                    size: 10,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  value,
                  style: TextStyle(color: AppColors.textPrimary, fontSize: 14),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// Atalho para rever o tutorial de primeiro acesso a qualquer momento.
class _TutorialSection extends StatelessWidget {
  const _TutorialSection();

  void _open(BuildContext context) {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => OnboardingScreen(onClose: () => Navigator.of(context).pop()),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: <Widget>[
        Text('COMO USAR', style: GhFonts.labelStyle(color: AppColors.textMuted)),
        const SizedBox(height: 8),
        _ProfileActionTile(
          icon: Icons.slideshow_outlined,
          title: 'Ver tutorial novamente',
          subtitle: 'Reveja o passo a passo das funcionalidades',
          onTap: () => _open(context),
        ),
      ],
    );
  }
}

/// Atalhos de Suporte: relatar um bug, pedir um jogo ou mandar duvidas.
class _SupportSection extends StatelessWidget {
  const _SupportSection();

  void _open(BuildContext context, SupportType type) {
    Navigator.of(context).push(
      MaterialPageRoute<void>(builder: (_) => SupportScreen(initialType: type)),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: <Widget>[
        Text('SUPORTE', style: GhFonts.labelStyle(color: AppColors.textMuted)),
        const SizedBox(height: 8),
        _ProfileActionTile(
          icon: Icons.bug_report_outlined,
          title: 'Relatar um bug',
          subtitle: 'Algo quebrou ou se comportou de forma estranha',
          onTap: () => _open(context, SupportType.bug),
        ),
        const SizedBox(height: 10),
        _ProfileActionTile(
          icon: Icons.add_circle_outline,
          title: 'Solicitar inclusão de jogo',
          subtitle: 'Peça a inclusão de um título no catálogo',
          onTap: () => _open(context, SupportType.gameRequest),
        ),
        const SizedBox(height: 10),
        _ProfileActionTile(
          icon: Icons.lightbulb_outline,
          title: 'Dúvidas ou sugestões',
          subtitle: 'Tem uma dúvida ou uma ideia para o DetoNOTE?',
          onTap: () => _open(context, SupportType.question),
        ),
      ],
    );
  }
}

/// Linha de acao do Perfil (icone + titulo + subtitulo + chevron).
class _ProfileActionTile extends StatelessWidget {
  const _ProfileActionTile({
    required this.icon,
    required this.title,
    required this.subtitle,
    required this.onTap,
  });

  final IconData icon;
  final String title;
  final String subtitle;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      behavior: HitTestBehavior.opaque,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
        decoration: ShapeDecoration(
          color: AppColors.surface,
          shape: GhShapes.card(border: AppColors.border),
        ),
        child: Row(
          children: <Widget>[
            Icon(icon, size: 18, color: AppColors.textMuted),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Text(
                    title,
                    style: TextStyle(
                      color: AppColors.textPrimary,
                      fontSize: 14,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    subtitle,
                    style: TextStyle(color: AppColors.textMuted, fontSize: 12),
                  ),
                ],
              ),
            ),
            Icon(Icons.chevron_right, size: 20, color: AppColors.textMuted),
          ],
        ),
      ),
    );
  }
}
