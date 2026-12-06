import 'package:flutter/material.dart';

import '../../../core/models/challenge.dart';
import '../../../core/models/friend.dart';
import '../../../core/models/library.dart';
import '../../../core/network/api_exception.dart';
import '../../../core/network/api_scope.dart';
import '../../../core/notifications/notification_service.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/gh_shape.dart';
import '../../../shared/widgets/back_to_home_button.dart';
import '../../../shared/widgets/empty_state.dart';
import '../../friends/state/friends_scope.dart';
import '../../library/state/library_scope.dart';
import '../data/challenge_repository.dart';
import '../state/challenge_controller.dart';
import 'challenge_create_sheet.dart';

/// Tela "Desafios": metas de jogos zerados, check-in diario e lembrete.
///
/// O progresso e sempre derivado da biblioteca: marcar um jogo como
/// "Concluído" avanca automaticamente o desafio.
class ChallengeScreen extends StatefulWidget {
  const ChallengeScreen({super.key, this.controller, this.onBack});

  /// Controller compartilhado com a Home (opcional). Quando nulo, a propria
  /// tela cria e descarta o seu, mantendo a tela utilizavel de forma isolada.
  final ChallengeController? controller;

  /// Seta de voltar para a Home (a aba de desafios fica fora da Home).
  final VoidCallback? onBack;

  @override
  State<ChallengeScreen> createState() => _ChallengeScreenState();
}

class _ChallengeScreenState extends State<ChallengeScreen> {
  ChallengeController? _controller;
  bool _reminderEnabled = false;
  bool _reminderBusy = false;
  TimeOfDay _reminderTime = const TimeOfDay(hour: 19, minute: 0);

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_controller != null) return;
    final ChallengeController? external = widget.controller;
    if (external != null) {
      _controller = external;
    } else {
      _controller = ChallengeController(
        ChallengeRepository(ApiScope.of(context)),
      )..load();
    }
    _loadReminder();
  }

  @override
  void dispose() {
    if (widget.controller == null) _controller?.dispose();
    super.dispose();
  }

  void _message(String text) {
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(text)));
  }

  Future<void> _loadReminder() async {
    try {
      bool enabled = await NotificationService.instance.isEnabled();
      final TimeOfDay time = await NotificationService.instance.reminderTime();
      // Se o jogador revogou a permissao nos ajustes do sistema, o lembrete nao
      // tem como ser entregue: reflete o estado real (desligado) e cancela.
      if (enabled && !await NotificationService.instance.hasPermission()) {
        await NotificationService.instance.disable();
        enabled = false;
      }
      if (!mounted) return;
      setState(() {
        _reminderEnabled = enabled;
        _reminderTime = time;
      });
    } catch (_) {
      // Plataforma sem suporte a notificacao local: mantem desligado.
    }
  }

  /// Deixa o jogador escolher o horario do lembrete diario.
  Future<void> _pickReminderTime() async {
    final TimeOfDay? picked = await showTimePicker(
      context: context,
      initialTime: _reminderTime,
      helpText: 'Horário do lembrete diário',
    );
    if (picked == null) return;
    try {
      await NotificationService.instance.setTime(picked);
      if (!mounted) return;
      setState(() => _reminderTime = picked);
      _message('Lembrete diário às ${_formatTime(picked)}.');
    } catch (_) {
      if (mounted) {
        _message('Não foi possível alterar o horário neste aparelho.');
      }
    }
  }

  static String _formatTime(TimeOfDay time) {
    String two(int value) => value.toString().padLeft(2, '0');
    return '${two(time.hour)}:${two(time.minute)}';
  }

  Future<void> _toggleReminder(bool value) async {
    setState(() => _reminderBusy = true);
    try {
      if (value) {
        final bool granted = await NotificationService.instance.enable(
          time: _reminderTime,
        );
        if (!mounted) return;
        setState(() {
          _reminderEnabled = granted;
          _reminderBusy = false;
        });
        if (!granted) {
          _message(
            'Permissão negada. Ative as notificações do DetoNOTE nos ajustes '
            'do aparelho para receber o lembrete.',
          );
        }
      } else {
        await NotificationService.instance.disable();
        if (!mounted) return;
        setState(() {
          _reminderEnabled = false;
          _reminderBusy = false;
        });
      }
    } catch (_) {
      if (!mounted) return;
      setState(() => _reminderBusy = false);
      _message('Não foi possível alterar o lembrete neste aparelho.');
    }
  }

  Future<void> _checkin() async {
    try {
      await _controller!.checkinToday();
      if (mounted) _message('Check-in registrado. Bom jogo!');
    } on ApiException catch (error) {
      if (mounted) _message(error.message);
    }
  }

  Future<void> _openCreate() async {
    final List<LibraryEntry> library =
        LibraryScope.maybeOf(context)?.entries ?? const <LibraryEntry>[];
    final bool? created = await showChallengeCreateSheet(
      context,
      _controller!,
      library: library,
    );
    if (created == true && mounted) _message('Desafio criado!');
  }

  Future<void> _cancel(Challenge challenge) async {
    final bool? confirmed = await _confirm(
      title: 'Cancelar desafio?',
      message:
          '"${challenge.title}" será encerrado, mas fica no seu histórico.',
      confirmLabel: 'Cancelar desafio',
    );
    if (confirmed != true) return;
    try {
      await _controller!.cancel(challenge.id);
      if (mounted) _message('Desafio cancelado.');
    } on ApiException catch (error) {
      if (mounted) _message(error.message);
    }
  }

  Future<void> _remove(Challenge challenge) async {
    final bool? confirmed = await _confirm(
      title: 'Remover desafio?',
      message: '"${challenge.title}" será apagado definitivamente.',
      confirmLabel: 'Remover',
      danger: true,
    );
    if (confirmed != true) return;
    try {
      await _controller!.remove(challenge.id);
      if (mounted) _message('Desafio removido.');
    } on ApiException catch (error) {
      if (mounted) _message(error.message);
    }
  }

  /// Aceita um convite recebido de um amigo.
  Future<void> _acceptInvite(ChallengeInvite invite) async {
    try {
      await _controller!.acceptInvite(invite);
      if (mounted) _message('Você entrou no desafio "${invite.title}".');
    } on ApiException catch (error) {
      if (mounted) _message(error.message);
    }
  }

  /// Recusa um convite recebido.
  Future<void> _declineInvite(ChallengeInvite invite) async {
    try {
      await _controller!.declineInvite(invite);
      if (mounted) _message('Convite recusado.');
    } on ApiException catch (error) {
      if (mounted) _message(error.message);
    }
  }

  /// Convida um amigo (pelo username) para o desafio.
  Future<void> _share(Challenge challenge) async {
    final List<Friend> friends =
        FriendsScope.maybeOf(context)?.friends ?? const <Friend>[];
    final String? username = await showDialog<String>(
      context: context,
      builder: (BuildContext context) =>
          _ShareChallengeDialog(friends: friends, title: challenge.title),
    );
    if (username == null || username.isEmpty) return;
    try {
      await _controller!.share(challenge.id, username);
      if (mounted) _message('Convite enviado para $username.');
    } on ApiException catch (error) {
      if (mounted) _message(error.message);
    }
  }

  /// Sai de um desafio compartilhado por um amigo.
  Future<void> _leave(Challenge challenge) async {
    final bool? confirmed = await _confirm(
      title: 'Sair do desafio?',
      message: 'Você deixará "${challenge.title}" e ele sumirá da sua lista.',
      confirmLabel: 'Sair do desafio',
      danger: true,
    );
    if (confirmed != true) return;
    try {
      await _controller!.leave(challenge.id);
      if (mounted) _message('Você saiu do desafio.');
    } on ApiException catch (error) {
      if (mounted) _message(error.message);
    }
  }

  Future<bool?> _confirm({
    required String title,
    required String message,
    required String confirmLabel,
    bool danger = false,
  }) {
    return showDialog<bool>(
      context: context,
      builder: (BuildContext context) => AlertDialog(
        title: Text(title),
        content: Text(message),
        actions: <Widget>[
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('Voltar'),
          ),
          FilledButton(
            style: danger
                ? FilledButton.styleFrom(
                    backgroundColor: AppColors.danger,
                    foregroundColor: Colors.white,
                  )
                : null,
            onPressed: () => Navigator.of(context).pop(true),
            child: Text(confirmLabel),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final ChallengeController controller = _controller!;

    return Scaffold(
      appBar: AppBar(
        leading: widget.onBack == null
            ? null
            : BackToHomeButton(onPressed: widget.onBack!),
        title: const Text('Desafios'),
        actions: <Widget>[
          IconButton(
            tooltip: 'Novo desafio',
            onPressed: _openCreate,
            icon: const Icon(Icons.add),
          ),
        ],
      ),
      body: SafeArea(
        child: ListenableBuilder(
          listenable: controller,
          builder: (BuildContext context, _) {
            if (controller.status == ChallengeLoadStatus.loading &&
                controller.challenges.isEmpty) {
              return const Center(child: CircularProgressIndicator());
            }
            if (controller.status == ChallengeLoadStatus.error &&
                controller.challenges.isEmpty) {
              return Center(
                child: Padding(
                  padding: const EdgeInsets.all(20),
                  child: EmptyState(
                    icon: Icons.cloud_off_outlined,
                    title: 'Não foi possível carregar seus desafios',
                    message: controller.errorMessage,
                    action: FilledButton.icon(
                      onPressed: controller.refresh,
                      icon: const Icon(Icons.refresh, size: 18),
                      label: const Text('Tentar novamente'),
                    ),
                  ),
                ),
              );
            }

            return RefreshIndicator(
              onRefresh: controller.refresh,
              child: ListView(
                physics: const AlwaysScrollableScrollPhysics(),
                padding: const EdgeInsets.fromLTRB(20, 8, 20, 28),
                children: <Widget>[
                  _CheckinCard(
                    checkin: controller.checkin,
                    onCheckin: _checkin,
                  ),
                  const SizedBox(height: 12),
                  _ReminderCard(
                    enabled: _reminderEnabled,
                    busy: _reminderBusy,
                    time: _reminderTime,
                    onChanged: _toggleReminder,
                    onPickTime: _pickReminderTime,
                  ),
                  ..._inviteSection(controller),
                  const SizedBox(height: 12),
                  _CreateTile(onTap: _openCreate),
                  const SizedBox(height: 22),
                  _FilterRow(
                    filter: controller.filter,
                    onChanged: controller.setFilter,
                  ),
                  const SizedBox(height: 12),
                  ..._challengeList(controller),
                ],
              ),
            );
          },
        ),
      ),
    );
  }

  /// Convites de desafio pendentes recebidos de amigos (vazio = nada a exibir).
  List<Widget> _inviteSection(ChallengeController controller) {
    if (controller.invites.isEmpty) return const <Widget>[];
    return <Widget>[
      const SizedBox(height: 22),
      Text(
        'CONVITES DE DESAFIO',
        style: GhFonts.labelStyle(color: AppColors.textMuted),
      ),
      const SizedBox(height: 8),
      ...controller.invites.map(
        (ChallengeInvite invite) => Padding(
          padding: const EdgeInsets.only(bottom: 10),
          child: _InviteCard(
            invite: invite,
            onAccept: () => _acceptInvite(invite),
            onDecline: () => _declineInvite(invite),
          ),
        ),
      ),
    ];
  }

  List<Widget> _challengeList(ChallengeController controller) {
    final List<Challenge> visible = controller.visibleChallenges;
    if (visible.isEmpty) {
      return <Widget>[
        EmptyState(
          icon: Icons.emoji_events_outlined,
          title: controller.challenges.isEmpty
              ? 'Você ainda não tem desafios'
              : 'Nenhum desafio neste filtro',
          message: controller.challenges.isEmpty
              ? 'Crie o primeiro acima — por exemplo, “zerar 4 jogos em 1 mês”.'
              : 'Troque o filtro para ver os demais desafios.',
        ),
      ];
    }
    return visible
        .map(
          (Challenge challenge) => Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: _ChallengeCard(
              challenge: challenge,
              onCancel: () => _cancel(challenge),
              onRemove: () => _remove(challenge),
              onShare: () => _share(challenge),
              onLeave: () => _leave(challenge),
            ),
          ),
        )
        .toList(growable: false);
  }
}

/// Habito diario: "voce jogou hoje?".
class _CheckinCard extends StatelessWidget {
  const _CheckinCard({required this.checkin, required this.onCheckin});

  final Checkin checkin;
  final Future<void> Function() onCheckin;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: ShapeDecoration(
        gradient: LinearGradient(
          colors: <Color>[
            AppColors.brand.withValues(alpha: 0.16),
            AppColors.surface,
          ],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        shape: GhShapes.card(border: AppColors.brand.withValues(alpha: 0.35)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Expanded(
                child: Text(
                  'Você jogou hoje?',
                  style: TextStyle(
                    color: AppColors.textPrimary,
                    fontSize: 17,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
              if (checkin.streak > 0)
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 10,
                    vertical: 4,
                  ),
                  decoration: ShapeDecoration(
                    color: AppColors.surfaceHigh,
                    shape: GhShapes.small(border: AppColors.border),
                  ),
                  child: Text(
                    '${checkin.streak} ${checkin.streak == 1 ? 'DIA' : 'DIAS'}',
                    style: GhFonts.labelStyle(
                      color: AppColors.textPrimary,
                      size: 10,
                      spacing: 0.8,
                      weight: FontWeight.w700,
                    ),
                  ),
                ),
            ],
          ),
          const SizedBox(height: 6),
          Text(
            checkin.checkedToday
                ? 'Check-in de hoje já registrado. Continue assim!'
                : 'Registre para manter sua constância.',
            style: TextStyle(
              color: AppColors.textMuted,
              fontSize: 12,
              height: 1.4,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            'TOTAL DE DIAS JOGADOS: ${checkin.totalDays}',
            style: GhFonts.labelStyle(
              color: AppColors.textMuted,
              size: 10,
              spacing: 0.8,
            ),
          ),
          const SizedBox(height: 14),
          if (checkin.checkedToday)
            Row(
              children: <Widget>[
                Icon(Icons.check_circle, color: AppColors.success, size: 20),
                const SizedBox(width: 8),
                Text(
                  'Joguei hoje',
                  style: TextStyle(
                    color: AppColors.success,
                    fontSize: 14,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ],
            )
          else
            SizedBox(
              width: double.infinity,
              child: FilledButton.icon(
                onPressed: onCheckin,
                icon: const Icon(Icons.sports_esports_outlined, size: 18),
                label: const Text('Marcar que joguei hoje'),
              ),
            ),
        ],
      ),
    );
  }
}

/// Liga/desliga o lembrete diario (notificacao local do aparelho).
class _ReminderCard extends StatelessWidget {
  const _ReminderCard({
    required this.enabled,
    required this.busy,
    required this.time,
    required this.onChanged,
    required this.onPickTime,
  });

  final bool enabled;
  final bool busy;
  final TimeOfDay time;
  final ValueChanged<bool> onChanged;
  final VoidCallback onPickTime;

  String get _timeLabel {
    String two(int value) => value.toString().padLeft(2, '0');
    return '${two(time.hour)}:${two(time.minute)}';
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
      decoration: ShapeDecoration(
        color: AppColors.surface,
        shape: GhShapes.card(border: AppColors.border),
      ),
      child: Row(
        children: <Widget>[
          Icon(
            enabled
                ? Icons.notifications_active_outlined
                : Icons.notifications_off_outlined,
            size: 20,
            color: enabled ? AppColors.brandSoft : AppColors.textMuted,
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Text(
                  'Lembrete diário',
                  style: TextStyle(
                    color: AppColors.textPrimary,
                    fontSize: 14,
                    fontWeight: FontWeight.w600,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  enabled
                      ? 'Vamos te perguntar todos os dias às $_timeLabel.'
                      : 'Um aviso por dia para você não perder o ritmo.',
                  style: TextStyle(color: AppColors.textMuted, fontSize: 11),
                ),
              ],
            ),
          ),
          if (busy)
            const SizedBox(
              width: 20,
              height: 20,
              child: CircularProgressIndicator(strokeWidth: 2),
            )
          else ...<Widget>[
            if (enabled)
              TextButton(
                onPressed: onPickTime,
                style: TextButton.styleFrom(
                  foregroundColor: AppColors.brandSoft,
                  minimumSize: const Size(0, 36),
                  padding: const EdgeInsets.symmetric(horizontal: 10),
                  textStyle: GhFonts.labelStyle(
                    color: AppColors.brandSoft,
                    size: 12,
                    weight: FontWeight.w700,
                  ),
                ),
                child: Text(_timeLabel),
              ),
            Switch(value: enabled, onChanged: onChanged),
          ],
        ],
      ),
    );
  }
}

/// Atalho "Novo desafio".
class _CreateTile extends StatelessWidget {
  const _CreateTile({required this.onTap});

  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: AppColors.surface,
      shape: GhShapes.card(border: AppColors.border),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
          child: Row(
            children: <Widget>[
              Container(
                padding: const EdgeInsets.all(8),
                decoration: ShapeDecoration(
                  color: AppColors.brand.withValues(alpha: 0.14),
                  shape: GhShapes.small(
                    border: AppColors.brand.withValues(alpha: 0.45),
                  ),
                ),
                child: Icon(Icons.add, size: 18, color: AppColors.brandSoft),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Text(
                      'Novo desafio',
                      style: TextStyle(
                        color: AppColors.textPrimary,
                        fontSize: 14,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      'Defina quantos jogos zerar e em quanto tempo.',
                      style: TextStyle(
                        color: AppColors.textMuted,
                        fontSize: 11,
                      ),
                    ),
                  ],
                ),
              ),
              Icon(Icons.chevron_right, size: 20, color: AppColors.textMuted),
            ],
          ),
        ),
      ),
    );
  }
}

/// Filtro por status (Todos / Em andamento / Concluído / ...).
class _FilterRow extends StatelessWidget {
  const _FilterRow({required this.filter, required this.onChanged});

  final ChallengeStatus? filter;
  final ValueChanged<ChallengeStatus?> onChanged;

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: Row(
        children: <Widget>[
          _FilterChip(
            label: 'Todos',
            selected: filter == null,
            onTap: () => onChanged(null),
          ),
          ...ChallengeStatus.values.map(
            (ChallengeStatus status) => Padding(
              padding: const EdgeInsets.only(left: 8),
              child: _FilterChip(
                label: status.label,
                selected: filter == status,
                onTap: () => onChanged(status),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _FilterChip extends StatelessWidget {
  const _FilterChip({
    required this.label,
    required this.selected,
    required this.onTap,
  });

  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return ChoiceChip(
      label: Text(label),
      selected: selected,
      onSelected: (_) => onTap(),
      showCheckmark: false,
      labelStyle: GhFonts.labelStyle(
        color: selected ? AppColors.onBrand : AppColors.textMuted,
        size: 11,
        spacing: 0.6,
        weight: FontWeight.w600,
      ),
      backgroundColor: AppColors.surfaceHigh,
      selectedColor: AppColors.brand,
      side: BorderSide(color: selected ? AppColors.brand : AppColors.border),
      shape: GhShapes.small(
        border: selected ? AppColors.brand : AppColors.border,
      ),
    );
  }
}

/// Um desafio: titulo, status, prazo e progresso.
class _ChallengeCard extends StatelessWidget {
  const _ChallengeCard({
    required this.challenge,
    required this.onCancel,
    required this.onRemove,
    required this.onShare,
    required this.onLeave,
  });

  final Challenge challenge;
  final VoidCallback onCancel;
  final VoidCallback onRemove;
  final VoidCallback onShare;
  final VoidCallback onLeave;

  Color get _accent {
    switch (challenge.status) {
      case ChallengeStatus.active:
        return AppColors.brand;
      case ChallengeStatus.completed:
        return AppColors.success;
      case ChallengeStatus.failed:
        return AppColors.danger;
      case ChallengeStatus.cancelled:
        return AppColors.textMuted;
    }
  }

  String get _caption {
    switch (challenge.status) {
      case ChallengeStatus.active:
        if (challenge.daysLeft > 0) {
          final String games = challenge.remainingCount == 1 ? 'jogo' : 'jogos';
          final String days = challenge.daysLeft == 1 ? 'dia' : 'dias';
          return 'Faltam ${challenge.remainingCount} $games em '
              '${challenge.daysLeft} $days.';
        }
        return 'Último dia do desafio.';
      case ChallengeStatus.completed:
        return 'Meta batida!';
      case ChallengeStatus.failed:
        return 'O prazo terminou antes da meta ser batida.';
      case ChallengeStatus.cancelled:
        return 'Desafio cancelado.';
    }
  }

  @override
  Widget build(BuildContext context) {
    final Color accent = _accent;

    return Container(
      padding: const EdgeInsets.all(16),
      decoration: ShapeDecoration(
        color: AppColors.surface,
        shape: GhShapes.card(border: AppColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              Expanded(
                child: Text(
                  challenge.title,
                  style: TextStyle(
                    color: AppColors.textPrimary,
                    fontSize: 15,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
              const SizedBox(width: 8),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                decoration: ShapeDecoration(
                  color: accent.withValues(alpha: 0.14),
                  shape: GhShapes.small(border: accent.withValues(alpha: 0.5)),
                ),
                child: Text(
                  challenge.statusLabel.toUpperCase(),
                  style: GhFonts.labelStyle(
                    color: accent,
                    size: 9,
                    spacing: 0.6,
                    weight: FontWeight.w700,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),
          Text(
            '${_formatDate(challenge.startDate)} → '
            '${_formatDate(challenge.endDate)} · ${challenge.periodDays} dias',
            style: GhFonts.labelStyle(color: AppColors.textMuted, size: 10),
          ),
          if (!challenge.isOwner) ...<Widget>[
            const SizedBox(height: 6),
            Row(
              children: <Widget>[
                Icon(
                  Icons.people_alt_outlined,
                  size: 13,
                  color: AppColors.brandSoft,
                ),
                const SizedBox(width: 6),
                Expanded(
                  child: Text(
                    'Compartilhado por ${challenge.ownerName}',
                    style: GhFonts.labelStyle(
                      color: AppColors.brandSoft,
                      size: 10,
                    ),
                  ),
                ),
              ],
            ),
          ],
          const SizedBox(height: 14),
          Row(
            children: <Widget>[
              Expanded(
                child: Text(
                  '${challenge.completedCount} de ${challenge.targetCount} zerados',
                  style: GhFonts.labelStyle(
                    color: AppColors.textMuted,
                    size: 10,
                    spacing: 0.8,
                  ),
                ),
              ),
              Text(
                '${challenge.progressPercent}%',
                style: GhFonts.labelStyle(
                  color: accent,
                  size: 11,
                  spacing: 0.5,
                  weight: FontWeight.w700,
                ),
              ),
            ],
          ),
          const SizedBox(height: 7),
          _ProgressBar(percent: challenge.progressPercent, color: accent),
          const SizedBox(height: 8),
          Text(
            _caption,
            style: TextStyle(color: AppColors.textMuted, fontSize: 12),
          ),
          if (challenge.games.isNotEmpty) ...<Widget>[
            const SizedBox(height: 12),
            ...challenge.games.map(
              (ChallengeGame game) => Padding(
                padding: const EdgeInsets.only(bottom: 4),
                child: Row(
                  children: <Widget>[
                    Icon(
                      game.completed
                          ? Icons.check_circle
                          : Icons.radio_button_unchecked,
                      size: 15,
                      color: game.completed
                          ? AppColors.success
                          : AppColors.textMuted,
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        game.title,
                        style: TextStyle(
                          color: game.completed
                              ? AppColors.textMuted
                              : AppColors.textPrimary,
                          fontSize: 12,
                          decoration: game.completed
                              ? TextDecoration.lineThrough
                              : null,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ],
          if (challenge.isShared) ...<Widget>[
            const SizedBox(height: 14),
            Text(
              'PLACAR DO DESAFIO',
              style: GhFonts.labelStyle(color: AppColors.textMuted),
            ),
            const SizedBox(height: 8),
            ...challenge.participants.map(
              (ChallengeParticipant participant) =>
                  _ParticipantRow(participant: participant, accent: accent),
            ),
          ],
          if (challenge.isOwner && challenge.shares.isNotEmpty) ...<Widget>[
            const SizedBox(height: 14),
            Text(
              'CONVIDADOS',
              style: GhFonts.labelStyle(color: AppColors.textMuted),
            ),
            const SizedBox(height: 8),
            ...challenge.shares.map(
              (ChallengeShare share) => Padding(
                padding: const EdgeInsets.only(bottom: 4),
                child: Row(
                  children: <Widget>[
                    Icon(
                      switch (share.status) {
                        ChallengeShareStatus.accepted => Icons.check_circle,
                        ChallengeShareStatus.pending => Icons.hourglass_empty,
                        ChallengeShareStatus.declined => Icons.cancel_outlined,
                      },
                      size: 15,
                      color: switch (share.status) {
                        ChallengeShareStatus.accepted => AppColors.success,
                        ChallengeShareStatus.pending => AppColors.brandSoft,
                        ChallengeShareStatus.declined => AppColors.textMuted,
                      },
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        share.name,
                        style: TextStyle(
                          color: share.isAccepted
                              ? AppColors.textPrimary
                              : AppColors.textMuted,
                          fontSize: 12,
                        ),
                      ),
                    ),
                    Text(
                      share.statusLabel,
                      style: GhFonts.labelStyle(
                        color: AppColors.textMuted,
                        size: 9,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ],
          const SizedBox(height: 12),
          Wrap(
            spacing: 10,
            runSpacing: 8,
            children: <Widget>[
              if (challenge.isOwner && challenge.isActive)
                OutlinedButton.icon(
                  onPressed: onShare,
                  icon: const Icon(Icons.person_add_alt_1_outlined, size: 18),
                  label: const Text('Compartilhar'),
                ),
              if (challenge.isOwner && challenge.isActive)
                OutlinedButton(
                  onPressed: onCancel,
                  child: const Text('Cancelar'),
                ),
              if (challenge.isOwner)
                TextButton(
                  onPressed: onRemove,
                  style: TextButton.styleFrom(
                    foregroundColor: AppColors.danger,
                  ),
                  child: const Text('Remover'),
                ),
              if (!challenge.isOwner)
                OutlinedButton.icon(
                  onPressed: onLeave,
                  icon: const Icon(Icons.logout, size: 18),
                  label: const Text('Sair do desafio'),
                ),
            ],
          ),
        ],
      ),
    );
  }

  static String _formatDate(DateTime date) {
    String two(int value) => value.toString().padLeft(2, '0');
    return '${two(date.day)}/${two(date.month)}/${date.year}';
  }
}

/// Linha do placar: nome do participante, progresso e barra.
class _ParticipantRow extends StatelessWidget {
  const _ParticipantRow({required this.participant, required this.accent});

  final ChallengeParticipant participant;
  final Color accent;

  @override
  Widget build(BuildContext context) {
    final Color color = participant.isMe ? accent : AppColors.textMuted;
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Text(
                '${participant.rank}º',
                style: GhFonts.labelStyle(
                  color: accent,
                  size: 10,
                  weight: FontWeight.w700,
                ),
              ),
              const SizedBox(width: 6),
              Text(
                '-',
                style: GhFonts.labelStyle(color: AppColors.textMuted, size: 10),
              ),
              const SizedBox(width: 6),
              Expanded(
                child: Row(
                  children: <Widget>[
                    if (participant.isOwner) ...<Widget>[
                      Icon(Icons.star, size: 13, color: AppColors.brandSoft),
                      const SizedBox(width: 4),
                    ],
                    Flexible(
                      child: Text(
                        participant.isMe
                            ? '${participant.name} (você)'
                            : participant.name,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(
                          color: participant.isMe
                              ? AppColors.textPrimary
                              : AppColors.textMuted,
                          fontSize: 12,
                          fontWeight: participant.isMe
                              ? FontWeight.w700
                              : FontWeight.w500,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              Text(
                '${participant.completedCount} de ${participant.targetCount}',
                style: GhFonts.labelStyle(color: color, size: 10),
              ),
            ],
          ),
          const SizedBox(height: 4),
          _ProgressBar(percent: participant.progressPercent, color: color),
        ],
      ),
    );
  }
}

/// Convite pendente recebido: aceitar ou recusar entrar no desafio do amigo.
class _InviteCard extends StatelessWidget {
  const _InviteCard({
    required this.invite,
    required this.onAccept,
    required this.onDecline,
  });

  final ChallengeInvite invite;
  final VoidCallback onAccept;
  final VoidCallback onDecline;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: ShapeDecoration(
        gradient: LinearGradient(
          colors: <Color>[
            AppColors.brandSoft.withValues(alpha: 0.14),
            AppColors.surface,
          ],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        shape: GhShapes.card(border: AppColors.brand.withValues(alpha: 0.4)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Icon(
                Icons.people_alt_outlined,
                size: 18,
                color: AppColors.brandSoft,
              ),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  invite.ownerName,
                  style: TextStyle(
                    color: AppColors.textPrimary,
                    fontSize: 14,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
              Text(
                'convite',
                style: GhFonts.labelStyle(
                  color: AppColors.brandSoft,
                  size: 9,
                  spacing: 0.6,
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          Text(
            invite.title,
            style: TextStyle(
              color: AppColors.textPrimary,
              fontSize: 14,
              fontWeight: FontWeight.w600,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            'Zerar ${invite.targetCount} '
            '${invite.targetCount == 1 ? 'jogo' : 'jogos'} até '
            '${_formatDate(invite.endDate)}',
            style: GhFonts.labelStyle(color: AppColors.textMuted, size: 10),
          ),
          if (invite.games.isNotEmpty) ...<Widget>[
            const SizedBox(height: 8),
            ...invite.games.map(
              (ChallengeGame game) => Padding(
                padding: const EdgeInsets.only(bottom: 2),
                child: Row(
                  children: <Widget>[
                    Icon(
                      Icons.flag_outlined,
                      size: 14,
                      color: AppColors.textMuted,
                    ),
                    const SizedBox(width: 6),
                    Expanded(
                      child: Text(
                        game.title,
                        style: TextStyle(
                          color: AppColors.textMuted,
                          fontSize: 12,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ],
          const SizedBox(height: 12),
          Row(
            children: <Widget>[
              Expanded(
                child: FilledButton(
                  onPressed: onAccept,
                  child: const Text('Aceitar'),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: OutlinedButton(
                  onPressed: onDecline,
                  child: const Text('Recusar'),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  static String _formatDate(DateTime date) {
    String two(int value) => value.toString().padLeft(2, '0');
    return '${two(date.day)}/${two(date.month)}/${date.year}';
  }
}

/// Dialogo para convidar um amigo (por username) para o desafio.
class _ShareChallengeDialog extends StatefulWidget {
  const _ShareChallengeDialog({required this.friends, required this.title});

  final List<Friend> friends;
  final String title;

  @override
  State<_ShareChallengeDialog> createState() => _ShareChallengeDialogState();
}

class _ShareChallengeDialogState extends State<_ShareChallengeDialog> {
  final TextEditingController _username = TextEditingController();
  String? _error;

  @override
  void dispose() {
    _username.dispose();
    super.dispose();
  }

  void _submit() {
    final String username = _username.text.trim();
    if (username.isEmpty) {
      setState(() => _error = 'Informe o username do amigo.');
      return;
    }
    Navigator.of(context).pop(username);
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Compartilhar desafio'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Text(
            'Convida um amigo para "${widget.title}". Ele poderá aceitar ou '
            'recusar.',
            style: TextStyle(
              color: AppColors.textMuted,
              fontSize: 12,
              height: 1.4,
            ),
          ),
          const SizedBox(height: 14),
          TextField(
            controller: _username,
            autofocus: true,
            textInputAction: TextInputAction.done,
            onSubmitted: (_) => _submit(),
            decoration: InputDecoration(
              labelText: 'Username do amigo',
              hintText: 'Ex.: bruno',
              errorText: _error,
            ),
          ),
          if (widget.friends.isNotEmpty) ...<Widget>[
            const SizedBox(height: 12),
            Text(
              'SEUS AMIGOS',
              style: GhFonts.labelStyle(color: AppColors.textMuted),
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: widget.friends
                  .map(
                    (Friend friend) => ActionChip(
                      label: Text(friend.displayName),
                      onPressed: () =>
                          Navigator.of(context).pop(friend.displayName),
                      backgroundColor: AppColors.surfaceHigh,
                      side: BorderSide(color: AppColors.border),
                      shape: GhShapes.small(border: AppColors.border),
                      labelStyle: GhFonts.labelStyle(
                        color: AppColors.textPrimary,
                        size: 11,
                        weight: FontWeight.w600,
                      ),
                    ),
                  )
                  .toList(growable: false),
            ),
          ],
        ],
      ),
      actions: <Widget>[
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('Cancelar'),
        ),
        FilledButton(onPressed: _submit, child: const Text('Compartilhar')),
      ],
    );
  }
}

/// Barra de progresso chanfrada, com a cor do status do desafio.
class _ProgressBar extends StatelessWidget {
  const _ProgressBar({required this.percent, required this.color});

  final int percent;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Container(
      height: 8,
      decoration: ShapeDecoration(
        color: AppColors.surfaceHigh,
        shape: GhShapes.small(border: AppColors.border),
      ),
      clipBehavior: Clip.antiAlias,
      child: Align(
        alignment: Alignment.centerLeft,
        child: FractionallySizedBox(
          widthFactor: percent.clamp(0, 100) / 100,
          child: Container(color: color),
        ),
      ),
    );
  }
}
