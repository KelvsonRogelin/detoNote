import 'package:flutter/material.dart';

import '../../../core/config/app_config.dart';
import '../../../core/models/friend.dart';
import '../../../core/models/library.dart';
import '../../../core/network/api_exception.dart';
import '../../../core/network/api_scope.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/gh_shape.dart';
import '../../../shared/widgets/empty_state.dart';
import '../../../shared/widgets/progress_milestone.dart';
import '../../library/presentation/library_screen.dart' show statusColor;
import '../data/friends_repository.dart';

/// Biblioteca de um amigo: status e progresso, sem as anotações privadas.
class FriendLibraryScreen extends StatefulWidget {
  const FriendLibraryScreen({super.key, required this.friend});

  final Friend friend;

  @override
  State<FriendLibraryScreen> createState() => _FriendLibraryScreenState();
}

class _FriendLibraryScreenState extends State<FriendLibraryScreen> {
  FriendsRepository? _repository;
  bool _started = false;

  List<LibraryEntry> _entries = const <LibraryEntry>[];
  bool _loading = true;
  String? _error;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _repository ??= FriendsRepository(ApiScope.of(context));
    if (!_started) {
      _started = true;
      _load();
    }
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final List<LibraryEntry> entries =
          await _repository!.friendLibrary(widget.friend.id);
      if (!mounted) return;
      setState(() {
        _entries = entries;
        _loading = false;
      });
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() {
        _error = error.message;
        _loading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text('Biblioteca de ${widget.friend.displayName}')),
      body: SafeArea(child: _body()),
    );
  }

  Widget _body() {
    if (_loading) {
      return const Center(child: CircularProgressIndicator());
    }
    if (_error != null) {
      return ListView(
        padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
        children: <Widget>[
          EmptyState(
            icon: Icons.cloud_off_outlined,
            title: 'Não foi possível carregar a biblioteca',
            message: _error,
            action: FilledButton.icon(
              onPressed: _load,
              icon: const Icon(Icons.refresh, size: 18),
              label: const Text('Tentar novamente'),
            ),
          ),
        ],
      );
    }

    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(20, 12, 20, 24),
        children: <Widget>[
          _Header(friend: widget.friend, total: _entries.length),
          const SizedBox(height: 8),
          Row(
            children: <Widget>[
              Icon(Icons.lock_outline, size: 13, color: AppColors.textMuted),
              const SizedBox(width: 6),
              Expanded(
                child: Text(
                  'Você vê o status e o progresso, mas não as anotações privadas.',
                  style: TextStyle(color: AppColors.textMuted, fontSize: 11),
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          if (_entries.isEmpty)
            EmptyState(
              icon: Icons.videogame_asset_outlined,
              title: '${widget.friend.displayName} ainda não tem jogos',
              message: 'Quando ele adicionar jogos à biblioteca, eles aparecem aqui.',
            )
          else
            ..._entries.map(
              (LibraryEntry entry) => Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: _FriendLibraryCard(entry: entry),
              ),
            ),
        ],
      ),
    );
  }
}

class _Header extends StatelessWidget {
  const _Header({required this.friend, required this.total});

  final Friend friend;
  final int total;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: ShapeDecoration(
        gradient: LinearGradient(
          colors: <Color>[
            AppColors.brand.withValues(alpha: 0.16),
            AppColors.surface,
          ],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        shape: GhShapes.card(border: AppColors.brand.withValues(alpha: 0.3)),
      ),
      child: Row(
        children: <Widget>[
          Container(
            width: 48,
            height: 48,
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
              friend.initials,
              style: GhFonts.labelStyle(
                color: AppColors.onBrand,
                size: 17,
                weight: FontWeight.w700,
              ),
            ),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Text(
                  friend.displayName,
                  style: TextStyle(
                    color: AppColors.textPrimary,
                    fontSize: 17,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 3),
                Text(
                  total == 0
                      ? 'Biblioteca vazia'
                      : '$total ${total == 1 ? 'jogo' : 'jogos'} na biblioteca',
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

class _FriendLibraryCard extends StatelessWidget {
  const _FriendLibraryCard({required this.entry});

  final LibraryEntry entry;

  @override
  Widget build(BuildContext context) {
    final ProgressStage stage = ProgressStage.fromValue(entry.progress);

    return Container(
      padding: const EdgeInsets.all(12),
      decoration: ShapeDecoration(
        color: AppColors.surface,
        shape: GhShapes.card(border: AppColors.border),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          _Cover(url: entry.game.coverUrl),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Text(
                  entry.game.title,
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    color: AppColors.textPrimary,
                    fontSize: 15,
                    fontWeight: FontWeight.w600,
                  ),
                ),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 6,
                  runSpacing: 6,
                  children: <Widget>[
                    _Badge(
                      label: entry.statusLabel,
                      color: statusColor(entry.status),
                    ),
                    if (entry.platform != null)
                      _Badge(label: entry.platform!.name, color: AppColors.accent),
                    if (entry.platinumAchieved)
                      _Badge(label: 'Platina', color: AppColors.success),
                  ],
                ),
                const SizedBox(height: 10),
                GhProgressTrack(stage: stage),
                const SizedBox(height: 5),
                Text(
                  '${stage.upperLabel} · ${stage.value}%',
                  style: GhFonts.labelStyle(
                    color: AppColors.textMuted,
                    size: 10,
                    spacing: 0.8,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _Cover extends StatelessWidget {
  const _Cover({required this.url});

  final String? url;

  @override
  Widget build(BuildContext context) {
    final Widget fallback = Container(
      width: 44,
      height: 44,
      decoration: ShapeDecoration(
        color: AppColors.surfaceHigh,
        shape: GhShapes.small(border: AppColors.border),
      ),
      child: Icon(
        Icons.videogame_asset_outlined,
        color: AppColors.textMuted,
        size: 22,
      ),
    );

    if (url == null || url!.isEmpty) return fallback;

    return Container(
      decoration: ShapeDecoration(shape: GhShapes.small()),
      clipBehavior: Clip.antiAlias,
      child: Image.network(
        AppConfig.resolveMediaUrl(url!),
        width: 44,
        height: 44,
        fit: BoxFit.cover,
        errorBuilder: (_, _, _) => fallback,
      ),
    );
  }
}

class _Badge extends StatelessWidget {
  const _Badge({required this.label, required this.color});

  final String label;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: ShapeDecoration(
        color: color.withValues(alpha: 0.16),
        shape: GhShapes.small(border: color.withValues(alpha: 0.5)),
      ),
      child: Text(
        label.toUpperCase(),
        style: GhFonts.labelStyle(
          color: color,
          size: 9,
          spacing: 0.8,
          weight: FontWeight.w600,
        ),
      ),
    );
  }
}
