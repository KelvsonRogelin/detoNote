import 'package:flutter/material.dart';

import '../../../core/config/app_config.dart';
import '../../../core/models/challenge.dart';
import '../../../core/models/library.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/gh_shape.dart';
import '../../../shared/widgets/empty_state.dart';
import '../../../shared/widgets/progress_milestone.dart';
import '../../auth/state/auth_controller.dart';
import '../../auth/state/auth_scope.dart';
import '../../challenge/state/challenge_controller.dart';
import '../../library/state/library_controller.dart';
import '../../library/state/library_scope.dart';
import '../../notifications/presentation/notification_bell.dart';

/// Painel pessoal montado a partir da sessão e da biblioteca compartilhada.
class HomeScreen extends StatelessWidget {
  const HomeScreen({
    super.key,
    required this.onOpenCatalog,
    required this.onOpenLibrary,
    required this.challenge,
    required this.onOpenChallenges,
  });

  final VoidCallback onOpenCatalog;
  final VoidCallback onOpenLibrary;
  final ChallengeController challenge;
  final VoidCallback onOpenChallenges;

  @override
  Widget build(BuildContext context) {
    final AuthController auth = AuthScope.of(context);
    final LibraryController library = LibraryScope.of(context);
    final String trimmedName = auth.user?.name.trim() ?? '';
    final String firstName =
        trimmedName.isEmpty ? 'jogador' : trimmedName.split(RegExp(r'\s+')).first;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Início'),
        actions: const <Widget>[NotificationBell()],
      ),
      body: SafeArea(
        child: ListenableBuilder(
          listenable: Listenable.merge(<Listenable>[library, challenge]),
          builder: (BuildContext context, _) {
            final List<LibraryEntry> entries = library.entries;
            final List<LibraryEntry> activeEntries = entries
                .where(
                  (LibraryEntry entry) =>
                      entry.status == GameStatus.playing ||
                      entry.status == GameStatus.paused,
                )
                .take(3)
                .toList(growable: false);
            final List<LibraryEntry> wishlistEntries = entries
                .where((LibraryEntry entry) => entry.status == GameStatus.wantToPlay)
                .take(3)
                .toList(growable: false);
            final int playingCount = entries
                .where(
                  (LibraryEntry entry) =>
                      entry.status == GameStatus.playing ||
                      entry.status == GameStatus.paused,
                )
                .length;
            final int wishlistCount =
                entries.where((LibraryEntry entry) => entry.status == GameStatus.wantToPlay).length;
            final int completedCount =
                entries.where((LibraryEntry entry) => entry.status == GameStatus.completed).length;

            return RefreshIndicator(
              onRefresh: library.refresh,
              child: ListView(
                physics: const AlwaysScrollableScrollPhysics(),
                padding: const EdgeInsets.fromLTRB(20, 8, 20, 28),
                children: <Widget>[
                  _WelcomeCard(firstName: firstName, total: entries.length),
                  const SizedBox(height: 20),
                  Row(
                    children: <Widget>[
                      Expanded(child: _StatCard(label: 'NA BIBLIOTECA', value: entries.length)),
                      const SizedBox(width: 10),
                      Expanded(child: _StatCard(label: 'EM ANDAMENTO', value: playingCount)),
                    ],
                  ),
                  const SizedBox(height: 10),
                  Row(
                    children: <Widget>[
                      Expanded(child: _StatCard(label: 'LISTA DE DESEJO', value: wishlistCount)),
                      const SizedBox(width: 10),
                      Expanded(child: _StatCard(label: 'CONCLUÍDOS', value: completedCount)),
                    ],
                  ),
                  const SizedBox(height: 16),
                  _ChallengesCard(
                    challenge: challenge,
                    onOpen: onOpenChallenges,
                  ),
                  const SizedBox(height: 24),
                  if (library.status == LibraryStatus.loading && entries.isEmpty)
                    const Padding(
                      padding: EdgeInsets.symmetric(vertical: 28),
                      child: Center(child: CircularProgressIndicator()),
                    )
                  else if (library.status == LibraryStatus.error && entries.isEmpty)
                    EmptyState(
                      icon: Icons.cloud_off_outlined,
                      title: 'Não foi possível carregar sua Home',
                      message: library.errorMessage,
                      action: FilledButton.icon(
                        onPressed: library.refresh,
                        icon: const Icon(Icons.refresh, size: 18),
                        label: const Text('Tentar novamente'),
                      ),
                    )
                  else if (entries.isEmpty)
                    EmptyState(
                      icon: Icons.videogame_asset_outlined,
                      title: 'Sua biblioteca está vazia',
                      message:
                          'Adicione jogos pelo catálogo para acompanhar seu progresso e montar sua lista de desejo.',
                      action: FilledButton.icon(
                        onPressed: onOpenCatalog,
                        icon: const Icon(Icons.add, size: 18),
                        label: const Text('Explorar catálogo'),
                      ),
                    )
                  else ...<Widget>[
                    _SectionHeading(
                      title: 'EM ANDAMENTO',
                      actionLabel: 'VER BIBLIOTECA',
                      onAction: onOpenLibrary,
                    ),
                    if (activeEntries.isEmpty)
                      _QuietMessage(
                        text: 'Você não tem jogos em andamento. Sua coleção está logo abaixo.',
                      )
                    else
                      ...activeEntries.map(
                        (LibraryEntry entry) => Padding(
                          padding: const EdgeInsets.only(bottom: 10),
                          child: _HomeEntryCard(
                            entry: entry,
                            showProgress: true,
                            onTap: onOpenLibrary,
                          ),
                        ),
                      ),
                    const SizedBox(height: 16),
                    _SectionHeading(
                      title: 'LISTA DE DESEJO',
                      actionLabel: 'VER TUDO',
                      onAction: onOpenLibrary,
                    ),
                    if (wishlistEntries.isEmpty)
                      _QuietMessage(text: 'Sua lista de desejo está vazia.')
                    else
                      ...wishlistEntries.map(
                        (LibraryEntry entry) => Padding(
                          padding: const EdgeInsets.only(bottom: 10),
                          child: _HomeEntryCard(
                            entry: entry,
                            showProgress: false,
                            onTap: onOpenLibrary,
                          ),
                        ),
                      ),
                  ],
                ],
              ),
            );
          },
        ),
      ),
    );
  }
}

class _WelcomeCard extends StatelessWidget {
  const _WelcomeCard({required this.firstName, required this.total});

  final String firstName;
  final int total;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: ShapeDecoration(
        gradient: LinearGradient(
          colors: <Color>[
            AppColors.brand.withValues(alpha: 0.18),
            AppColors.surface,
          ],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        shape: GhShapes.card(border: AppColors.brand.withValues(alpha: 0.35)),
      ),
      child: Row(
        children: <Widget>[
          Container(
            width: 46,
            height: 46,
            alignment: Alignment.center,
            decoration: ShapeDecoration(
              color: AppColors.brand,
              shape: GhShapes.small(),
            ),
            child: Icon(Icons.grid_view_rounded, color: AppColors.onBrand, size: 23),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Text(
                  'Olá, $firstName',
                  style: TextStyle(
                    color: AppColors.textPrimary,
                    fontSize: 20,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 3),
                Text(
                  total == 0
                      ? 'Seu próximo jogo começa no catálogo.'
                      : '$total ${total == 1 ? 'jogo' : 'jogos'} na sua coleção.',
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

class _StatCard extends StatelessWidget {
  const _StatCard({required this.label, required this.value});

  final String label;
  final int value;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
      decoration: ShapeDecoration(
        color: AppColors.surface,
        shape: GhShapes.card(border: AppColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Text(
            label,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              color: AppColors.textMuted,
              fontSize: 9,
              fontWeight: FontWeight.w600,
              letterSpacing: 0.7,
            ),
          ),
          const SizedBox(height: 5),
          Text(
            '$value',
            style: TextStyle(
              color: AppColors.textPrimary,
              fontSize: 22,
              fontWeight: FontWeight.w700,
            ),
          ),
        ],
      ),
    );
  }
}

class _SectionHeading extends StatelessWidget {
  const _SectionHeading({
    required this.title,
    required this.actionLabel,
    required this.onAction,
  });

  final String title;
  final String actionLabel;
  final VoidCallback onAction;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Row(
        children: <Widget>[
          Expanded(
            child: Text(
              title,
              style: TextStyle(
                color: AppColors.textMuted,
                fontSize: 11,
                fontWeight: FontWeight.w700,
                letterSpacing: 1,
              ),
            ),
          ),
          TextButton(
            onPressed: onAction,
            style: TextButton.styleFrom(
              foregroundColor: AppColors.brandSoft,
              padding: const EdgeInsets.symmetric(horizontal: 4),
              minimumSize: Size.zero,
              tapTargetSize: MaterialTapTargetSize.shrinkWrap,
            ),
            child: Text(
              actionLabel,
              style: const TextStyle(fontSize: 10, fontWeight: FontWeight.w700),
            ),
          ),
        ],
      ),
    );
  }
}

class _HomeEntryCard extends StatelessWidget {
  const _HomeEntryCard({
    required this.entry,
    required this.showProgress,
    required this.onTap,
  });

  final LibraryEntry entry;
  final bool showProgress;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final ProgressStage stage = ProgressStage.fromValue(entry.progress);
    return Material(
      color: AppColors.surface,
      shape: GhShapes.card(border: AppColors.border),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Row(
            children: <Widget>[
              _HomeCover(url: entry.game.coverUrl),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Text(
                      entry.game.title,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        color: AppColors.textPrimary,
                        fontSize: 14,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    const SizedBox(height: 5),
                    Text(
                      entry.statusLabel.toUpperCase(),
                      style: TextStyle(
                        color: entry.status == GameStatus.wantToPlay
                            ? AppColors.accent
                            : AppColors.brandSoft,
                        fontSize: 9,
                        fontWeight: FontWeight.w700,
                        letterSpacing: 0.7,
                      ),
                    ),
                    if (showProgress) ...<Widget>[
                      const SizedBox(height: 9),
                      GhProgressTrack(stage: stage, height: 8),
                      const SizedBox(height: 4),
                      Text(
                        '${stage.upperLabel} · ${stage.value}%',
                        style: TextStyle(color: AppColors.textMuted, fontSize: 9),
                      ),
                    ],
                  ],
                ),
              ),
              Icon(Icons.chevron_right, color: AppColors.textMuted, size: 20),
            ],
          ),
        ),
      ),
    );
  }
}

class _HomeCover extends StatelessWidget {
  const _HomeCover({required this.url});

  final String? url;

  @override
  Widget build(BuildContext context) {
    final Widget fallback = Container(
      width: 54,
      height: 64,
      alignment: Alignment.center,
      decoration: ShapeDecoration(
        color: AppColors.surfaceHigh,
        shape: GhShapes.small(border: AppColors.border),
      ),
      child: Icon(Icons.videogame_asset_outlined, color: AppColors.textMuted, size: 24),
    );
    if (url == null || url!.isEmpty) return fallback;
    return Container(
      width: 54,
      height: 64,
      decoration: ShapeDecoration(shape: GhShapes.small()),
      clipBehavior: Clip.antiAlias,
      child: Image.network(
        AppConfig.resolveMediaUrl(url!),
        width: 54,
        height: 64,
        fit: BoxFit.cover,
        errorBuilder: (_, _, _) => fallback,
      ),
    );
  }
}

/// Resumo dos desafios na Home, com atalho para a seção completa.
class _ChallengesCard extends StatelessWidget {
  const _ChallengesCard({required this.challenge, required this.onOpen});

  final ChallengeController challenge;
  final VoidCallback onOpen;

  @override
  Widget build(BuildContext context) {
    final List<Challenge> active = challenge.challenges
        .where((Challenge item) => item.isActive)
        .take(2)
        .toList(growable: false);
    final int activeCount = challenge.activeCount;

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
            children: <Widget>[
              Icon(
                Icons.emoji_events_outlined,
                size: 18,
                color: AppColors.brandSoft,
              ),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  'DESAFIOS',
                  style: TextStyle(
                    color: AppColors.textMuted,
                    fontSize: 11,
                    fontWeight: FontWeight.w700,
                    letterSpacing: 1,
                  ),
                ),
              ),
              if (challenge.checkin.checkedToday)
                Row(
                  children: <Widget>[
                    Icon(Icons.check_circle, size: 14, color: AppColors.success),
                    const SizedBox(width: 4),
                    Text(
                      'JOGUEI HOJE',
                      style: GhFonts.labelStyle(
                        color: AppColors.success,
                        size: 9,
                        spacing: 0.6,
                        weight: FontWeight.w700,
                      ),
                    ),
                  ],
                ),
            ],
          ),
          const SizedBox(height: 10),
          if (activeCount == 0)
            Text(
              'Defina sua meta: quantos jogos zerar e em quanto tempo.',
              style: TextStyle(
                color: AppColors.textMuted,
                fontSize: 12,
                height: 1.4,
              ),
            )
          else ...<Widget>[
            Text(
              activeCount == 1
                  ? '1 desafio em andamento'
                  : '$activeCount desafios em andamento',
              style: TextStyle(
                color: AppColors.textPrimary,
                fontSize: 14,
                fontWeight: FontWeight.w600,
              ),
            ),
            ...active.map(
              (Challenge item) => Padding(
                padding: const EdgeInsets.only(top: 10),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Row(
                      children: <Widget>[
                        Expanded(
                          child: Text(
                            item.title,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: TextStyle(
                              color: AppColors.textPrimary,
                              fontSize: 12,
                            ),
                          ),
                        ),
                        Text(
                          '${item.completedCount}/${item.targetCount}',
                          style: GhFonts.labelStyle(
                            color: AppColors.textMuted,
                            size: 10,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    _MiniBar(percent: item.progressPercent),
                  ],
                ),
              ),
            ),
          ],
          const SizedBox(height: 14),
          SizedBox(
            width: double.infinity,
            child: OutlinedButton(
              onPressed: onOpen,
              child: const Text('Abrir desafios'),
            ),
          ),
        ],
      ),
    );
  }
}

/// Barra de progresso compacta da Home.
class _MiniBar extends StatelessWidget {
  const _MiniBar({required this.percent});

  final int percent;

  @override
  Widget build(BuildContext context) {
    return Container(
      height: 6,
      decoration: ShapeDecoration(
        color: AppColors.surfaceHigh,
        shape: GhShapes.small(border: AppColors.border),
      ),
      clipBehavior: Clip.antiAlias,
      child: Align(
        alignment: Alignment.centerLeft,
        child: FractionallySizedBox(
          widthFactor: percent.clamp(0, 100) / 100,
          child: Container(color: AppColors.brand),
        ),
      ),
    );
  }
}

class _QuietMessage extends StatelessWidget {
  const _QuietMessage({required this.text});

  final String text;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 12),
      child: Text(text, style: TextStyle(color: AppColors.textMuted, fontSize: 12)),
    );
  }
}
