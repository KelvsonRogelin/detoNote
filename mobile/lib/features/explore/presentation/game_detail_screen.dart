import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../core/config/app_config.dart';
import '../../../core/models/catalog.dart';
import '../../../core/models/library.dart';
import '../../../core/network/api_exception.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/gh_shape.dart';
import '../../../shared/widgets/bought_toggle.dart';
import '../../../shared/widgets/platform_badge.dart';
import '../../library/presentation/library_entry_sheet.dart';
import '../../library/state/library_controller.dart';

/// Detalhe do jogo: capa, plataformas, descricao e onde comprar (links de afiliado).
class GameDetailScreen extends StatelessWidget {
  const GameDetailScreen({
    super.key,
    required this.game,
    required this.library,
  });

  final Game game;
  final LibraryController library;

  Future<void> _addToLibrary(
    BuildContext context,
    LibraryController library,
  ) async {
    final ScaffoldMessengerState messenger = ScaffoldMessenger.of(context);
    try {
      await library.add(game.id);
      if (!context.mounted) return;
      messenger
        ..hideCurrentSnackBar()
        ..showSnackBar(
          SnackBar(content: Text('"${game.title}" adicionado à biblioteca.')),
        );
    } on ApiException catch (error) {
      if (!context.mounted) return;
      messenger
        ..hideCurrentSnackBar()
        ..showSnackBar(SnackBar(content: Text(error.message)));
    }
  }

  /// Marcar "Comprado" esconde os links; se o jogo ainda nao esta na
  /// biblioteca, a marcacao ja entra como uma entrada nova.
  Future<void> _togglePurchased(
    BuildContext context,
    LibraryController library,
    bool value,
  ) async {
    final ScaffoldMessengerState messenger = ScaffoldMessenger.of(context);
    try {
      if (library.containsGame(game.id)) {
        await library.update(game.id, <String, dynamic>{'purchased': value});
        messenger
          ..hideCurrentSnackBar()
          ..showSnackBar(
            SnackBar(
              content: Text(
                value
                    ? 'Marcado como comprado.'
                    : 'Marcação de compra removida.',
              ),
            ),
          );
      } else if (value) {
        await library.add(game.id, purchased: true);
        messenger
          ..hideCurrentSnackBar()
          ..showSnackBar(
            SnackBar(
              content: Text(
                '"${game.title}" entrou na biblioteca como comprado.',
              ),
            ),
          );
      }
    } on ApiException catch (error) {
      messenger
        ..hideCurrentSnackBar()
        ..showSnackBar(SnackBar(content: Text(error.message)));
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(game.title)),
      body: SafeArea(
        child: ListenableBuilder(
          listenable: library,
          builder: (BuildContext context, _) => _GameDetailBody(
            game: game,
            library: library,
            onAddToLibrary: _addToLibrary,
            onTogglePurchased: _togglePurchased,
          ),
        ),
      ),
    );
  }
}

class _GameDetailBody extends StatelessWidget {
  const _GameDetailBody({
    required this.game,
    required this.library,
    required this.onAddToLibrary,
    required this.onTogglePurchased,
  });

  final Game game;
  final LibraryController library;
  final Future<void> Function(BuildContext, LibraryController) onAddToLibrary;
  final Future<void> Function(BuildContext, LibraryController, bool)
  onTogglePurchased;

  @override
  Widget build(BuildContext context) {
    // Ofertas da mais barata para a mais cara (preco ausente por ultimo).
    final List<Offer> offers = game.offers.toList()
      ..sort((Offer a, Offer b) {
        final bool aHasPrice = a.priceCents != null;
        final bool bHasPrice = b.priceCents != null;
        if (aHasPrice != bHasPrice) return aHasPrice ? -1 : 1;
        final int byPrice = (a.priceCents ?? 0).compareTo(b.priceCents ?? 0);
        return byPrice != 0
            ? byPrice
            : a.store.toLowerCase().compareTo(b.store.toLowerCase());
      });
    final int? bestOfferId = offers
        .where((Offer offer) => offer.priceCents != null)
        .map((Offer offer) => offer.id)
        .firstOrNull;
    final LibraryEntry? libraryEntry = library.entryFor(game.id);
    final bool purchased = libraryEntry?.purchased ?? false;

    return ListView(
      padding: const EdgeInsets.fromLTRB(20, 8, 20, 32),
      children: <Widget>[
        _Cover(url: game.coverUrl, title: game.title),
        const SizedBox(height: 20),
        Text(
          game.title,
          style: TextStyle(
            color: AppColors.textPrimary,
            fontSize: 24,
            fontWeight: FontWeight.w700,
          ),
        ),
        const SizedBox(height: 6),
        _Subtitle(game: game),
        if (game.isNewRelease) ...<Widget>[
          const SizedBox(height: 8),
          Align(
            alignment: Alignment.centerLeft,
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
              decoration: ShapeDecoration(
                color: AppColors.accent.withValues(alpha: 0.16),
                shape: GhShapes.small(
                  border: AppColors.accent.withValues(alpha: 0.5),
                ),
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
            ),
          ),
        ],
        if (game.platformNames.isNotEmpty) ...<Widget>[
          const SizedBox(height: 12),
          Wrap(
            spacing: 6,
            runSpacing: 6,
            children: game.platforms
                .map(
                  (GamePlatform item) => _PlatformBadge(
                    label: item.edition == null || item.edition!.isEmpty
                        ? item.platform.name
                        : '${item.platform.name} · ${item.edition}',
                  ),
                )
                .toList(growable: false),
          ),
        ],
        if (game.description != null &&
            game.description!.isNotEmpty) ...<Widget>[
          const SizedBox(height: 16),
          Text(
            game.description!,
            style: TextStyle(
              color: AppColors.textMuted,
              fontSize: 14,
              height: 1.5,
            ),
          ),
        ],
        const SizedBox(height: 20),
        SizedBox(
          width: double.infinity,
          child: library.status == LibraryStatus.loading
              ? FilledButton.icon(
                  onPressed: null,
                  icon: const SizedBox(
                    width: 18,
                    height: 18,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  ),
                  label: const Text('Carregando biblioteca...'),
                )
              : libraryEntry == null
              ? FilledButton.icon(
                  onPressed: () => onAddToLibrary(context, library),
                  icon: const Icon(Icons.add_rounded),
                  label: const Text('Adicionar à biblioteca'),
                )
              : FilledButton.icon(
                  onPressed: () =>
                      showLibraryEntrySheet(context, library, libraryEntry),
                  icon: const Icon(Icons.library_books_outlined),
                  label: const Text('Acessar na biblioteca'),
                ),
        ),
        if (offers.isNotEmpty) ...<Widget>[
          const SizedBox(height: 28),
          Row(
            children: <Widget>[
              Expanded(
                child: Text(
                  'ONDE COMPRAR',
                  style: GhFonts.labelStyle(
                    color: AppColors.textPrimary,
                    size: 12,
                    spacing: 1.0,
                    weight: FontWeight.w700,
                  ),
                ),
              ),
              BoughtCheckbox(
                value: purchased,
                onChanged: (bool value) =>
                    onTogglePurchased(context, library, value),
              ),
            ],
          ),
          const SizedBox(height: 4),
          Text(
            'A compra é concluída no site da loja parceira.',
            style: GhFonts.labelStyle(
              color: AppColors.textMuted,
              size: 10,
              spacing: 0.4,
            ),
          ),
          const SizedBox(height: 12),
          if (purchased)
            const BoughtNotice()
          else
            ...offers.map(
              (Offer offer) => _OfferTile(
                offer: offer,
                isBestPrice: offer.id == bestOfferId,
              ),
            ),
        ],
      ],
    );
  }
}

/// Abre o link da loja em uma aba/app externo.
Future<void> _openStore(BuildContext context, Offer offer) async {
  final ScaffoldMessengerState messenger = ScaffoldMessenger.of(context);
  final Uri uri = Uri.tryParse(offer.url) ?? Uri();
  if (uri.scheme.isEmpty) {
    messenger
      ..hideCurrentSnackBar()
      ..showSnackBar(
        const SnackBar(content: Text('Link da loja indisponível.')),
      );
    return;
  }
  final bool launched = await launchUrl(
    uri,
    mode: LaunchMode.externalApplication,
  );
  if (!launched) {
    messenger
      ..hideCurrentSnackBar()
      ..showSnackBar(
        const SnackBar(content: Text('Não foi possível abrir a loja.')),
      );
  }
}

class _OfferTile extends StatelessWidget {
  const _OfferTile({required this.offer, required this.isBestPrice});

  final Offer offer;
  final bool isBestPrice;

  @override
  Widget build(BuildContext context) {
    final List<String> extras = <String>[
      if (offer.edition != null && offer.edition!.isNotEmpty) offer.edition!,
    ];

    return Container(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.all(14),
      decoration: ShapeDecoration(
        color: AppColors.surface,
        shape: GhShapes.card(border: AppColors.border),
      ),
      child: Row(
        children: <Widget>[
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Row(
                  children: <Widget>[
                    Flexible(
                      child: Text(
                        offer.store,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(
                          color: AppColors.textPrimary,
                          fontSize: 14,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                    if (offer.platform != null) ...<Widget>[
                      const SizedBox(width: 8),
                      Flexible(child: PlatformBadge(name: offer.platform!.name)),
                    ],
                    if (isBestPrice) ...<Widget>[
                      const SizedBox(width: 8),
                      const _BestPriceBadge(),
                    ],
                  ],
                ),
                const SizedBox(height: 4),
                Text(
                  <String>[
                    if (offer.priceLabel.isNotEmpty)
                      offer.priceLabel
                    else
                      'Ver preço na loja',
                    ...extras,
                  ].join(' · '),
                  style: GhFonts.labelStyle(
                    color: AppColors.textMuted,
                    size: 11,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: 12),
          FilledButton(
            onPressed: () => _openStore(context, offer),
            style: FilledButton.styleFrom(
              padding: const EdgeInsets.symmetric(horizontal: 16),
            ),
            child: const Text('Comprar'),
          ),
        ],
      ),
    );
  }
}

class _BestPriceBadge extends StatelessWidget {
  const _BestPriceBadge();

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: ShapeDecoration(
        color: AppColors.success.withValues(alpha: 0.16),
        shape: GhShapes.small(border: AppColors.success.withValues(alpha: 0.5)),
      ),
      child: Text(
        'MELHOR PREÇO',
        style: GhFonts.labelStyle(
          color: AppColors.success,
          size: 9,
          spacing: 0.8,
          weight: FontWeight.w700,
        ),
      ),
    );
  }
}

class _Cover extends StatelessWidget {
  const _Cover({required this.url, required this.title});

  final String? url;
  final String title;

  @override
  Widget build(BuildContext context) {
    final Widget fallback = Container(
      height: 200,
      decoration: ShapeDecoration(
        color: AppColors.surfaceHigh,
        shape: GhShapes.card(border: AppColors.border),
      ),
      child: Center(
        child: Text(
          title.isEmpty ? '?' : title[0].toUpperCase(),
          style: TextStyle(
            color: AppColors.textMuted,
            fontSize: 48,
            fontWeight: FontWeight.w700,
          ),
        ),
      ),
    );

    if (url == null || url!.isEmpty) return fallback;

    return Container(
      decoration: ShapeDecoration(shape: GhShapes.card()),
      clipBehavior: Clip.antiAlias,
      child: Image.network(
        AppConfig.resolveMediaUrl(url!),
        height: 200,
        width: double.infinity,
        fit: BoxFit.cover,
        errorBuilder: (_, _, _) => fallback,
        loadingBuilder:
            (BuildContext context, Widget child, ImageChunkEvent? progress) {
              if (progress == null) return child;
              return fallback;
            },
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
      if (game.developer != null && game.developer!.isNotEmpty) game.developer!,
    ];

    if (parts.isEmpty) return const SizedBox.shrink();

    return Text(
      parts.join(' · ').toUpperCase(),
      style: GhFonts.labelStyle(
        color: AppColors.textMuted,
        size: 11,
        spacing: 0.8,
      ),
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
