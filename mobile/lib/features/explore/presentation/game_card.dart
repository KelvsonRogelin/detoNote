import 'package:flutter/material.dart';

import '../../../core/config/app_config.dart';
import '../../../core/models/catalog.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/gh_shape.dart';

/// Item do catalogo exibido na aba "Catálogo".
class GameCard extends StatelessWidget {
  const GameCard({
    super.key,
    required this.game,
    this.onTap,
    this.isInLibrary = false,
    this.onAdd,
    this.onRemove,
  });

  final Game game;
  final VoidCallback? onTap;
  final bool isInLibrary;
  final VoidCallback? onAdd;

  /// Acao do selo quando o jogo ja esta na biblioteca (remover da lista).
  final VoidCallback? onRemove;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: AppColors.surface,
      shape: GhShapes.card(border: AppColors.border),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              _Cover(url: game.coverUrl),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Text(
                      game.title,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        color: AppColors.textPrimary,
                        fontSize: 15,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    const SizedBox(height: 4),
                    _Subtitle(game: game),
                    if (game.isNewRelease) ...<Widget>[
                      const SizedBox(height: 6),
                      const _NewReleaseBadge(),
                    ],
                    if (game.platformNames.isNotEmpty) ...<Widget>[
                      const SizedBox(height: 10),
                      Wrap(
                        spacing: 6,
                        runSpacing: 6,
                        children: game.platformNames
                            .map((String name) => _PlatformBadge(label: name))
                            .toList(growable: false),
                      ),
                    ],
                  ],
                ),
              ),
              if (onAdd != null) ...<Widget>[
                const SizedBox(width: 8),
                _LibraryAction(
                  isInLibrary: isInLibrary,
                  onAdd: onAdd!,
                  onRemove: onRemove,
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

/// Botao de adicionar/remover o jogo da biblioteca, exibido no card.
class _LibraryAction extends StatelessWidget {
  const _LibraryAction({required this.isInLibrary, required this.onAdd, this.onRemove});

  final bool isInLibrary;
  final VoidCallback onAdd;
  final VoidCallback? onRemove;

  @override
  Widget build(BuildContext context) {
    if (isInLibrary) {
      // Usa um simbolo de remocao explicito para deixar a acao clara.
      return IconButton(
        onPressed: onRemove,
        tooltip: 'Remover da biblioteca',
        icon: Icon(Icons.remove_circle_outline_rounded, color: AppColors.danger, size: 20),
        style: IconButton.styleFrom(
          backgroundColor: AppColors.danger.withValues(alpha: 0.16),
          shape: GhShapes.small(border: AppColors.danger.withValues(alpha: 0.5)),
        ),
      );
    }

    return IconButton(
      onPressed: onAdd,
      tooltip: 'Adicionar à biblioteca',
      icon: Icon(Icons.add_rounded, color: AppColors.brandSoft),
      style: IconButton.styleFrom(
        backgroundColor: AppColors.brand.withValues(alpha: 0.16),
        shape: GhShapes.small(),
      ),
    );
  }
}

class _Cover extends StatelessWidget {
  const _Cover({required this.url});

  final String? url;

  static const double _size = 72;

  @override
  Widget build(BuildContext context) {
    final Widget fallback = Container(
      width: _size,
      height: _size,
      decoration: ShapeDecoration(
        color: AppColors.surfaceHigh,
        shape: GhShapes.small(border: AppColors.border),
      ),
      child: Icon(Icons.videogame_asset_outlined, color: AppColors.textMuted, size: 26),
    );

    if (url == null || url!.isEmpty) return fallback;

    return Container(
      decoration: ShapeDecoration(shape: GhShapes.small()),
      clipBehavior: Clip.antiAlias,
      child: Image.network(
        AppConfig.resolveMediaUrl(url!),
        width: _size,
        height: _size,
        fit: BoxFit.cover,
        errorBuilder: (_, _, _) => fallback,
        loadingBuilder: (BuildContext context, Widget child, ImageChunkEvent? progress) {
          if (progress == null) return child;
          return fallback;
        },
      ),
    );
  }
}

class _NewReleaseBadge extends StatelessWidget {
  const _NewReleaseBadge();

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 3),
      decoration: ShapeDecoration(
        color: AppColors.accent.withValues(alpha: 0.16),
        shape: GhShapes.small(border: AppColors.accent.withValues(alpha: 0.5)),
      ),
      child: Text(
        'LANÇAMENTO',
        style: GhFonts.labelStyle(
          color: AppColors.accent,
          size: 9,
          spacing: 0.8,
          weight: FontWeight.w700,
        ),
      ),
    );
  }
}

class _Subtitle extends StatelessWidget {
  const _Subtitle({required this.game});

  final Game game;

  @override
  Widget build(BuildContext context) {
    final String year = game.releaseDate?.year.toString() ?? '';
    final List<String> parts = <String>[
      if (game.genre != null && game.genre!.isNotEmpty) genreLabel(game.genre),
      if (year.isNotEmpty) year,
    ];

    if (parts.isEmpty) return const SizedBox.shrink();

    return Text(
      parts.join(' · ').toUpperCase(),
      style: GhFonts.labelStyle(color: AppColors.textMuted, size: 11, spacing: 0.8),
    );
  }
}

class _PlatformBadge extends StatelessWidget {
  const _PlatformBadge({required this.label});

  final String label;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: ShapeDecoration(
        color: AppColors.brand.withValues(alpha: 0.16),
        shape: GhShapes.small(border: AppColors.brand.withValues(alpha: 0.5)),
      ),
      child: Text(
        label.toUpperCase(),
        style: GhFonts.labelStyle(
          color: AppColors.brandSoft,
          size: 9,
          spacing: 0.8,
          weight: FontWeight.w700,
        ),
      ),
    );
  }
}
