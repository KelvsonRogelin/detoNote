import 'package:flutter/material.dart';

import '../../../core/models/catalog.dart';
import '../../../core/models/support.dart';
import '../../../core/network/api_exception.dart';
import '../../../core/network/api_scope.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/gh_shape.dart';
import '../../../shared/widgets/back_to_home_button.dart';
import '../../../shared/widgets/empty_state.dart';
import '../../library/state/library_controller.dart';
import '../../library/state/library_scope.dart';
import '../../support/presentation/support_screen.dart';
import '../data/catalog_repository.dart';
import '../state/catalog_controller.dart';
import 'game_card.dart';
import 'game_detail_screen.dart';

/// Aba "Catálogo": catalogo de jogos com busca por titulo e filtro por plataforma.
class ExploreScreen extends StatefulWidget {
  const ExploreScreen({super.key, this.onBack});

  /// Seta de voltar para a Home (a aba do catálogo fica fora da Home).
  final VoidCallback? onBack;

  @override
  State<ExploreScreen> createState() => _ExploreScreenState();
}

class _ExploreScreenState extends State<ExploreScreen> {
  final TextEditingController _searchController = TextEditingController();
  CatalogController? _controller;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    // Cria o controller na primeira vez, ja com o ApiClient compartilhado.
    _controller ??= CatalogController(CatalogRepository(ApiScope.of(context)))
      ..load();
  }

  @override
  void dispose() {
    _searchController.dispose();
    _controller?.dispose();
    super.dispose();
  }

  void _clearSearch() {
    _searchController.clear();
    _controller?.onQueryChanged('');
  }

  void _requestGame(String gameTitle) {
    final String title = gameTitle.trim();
    if (title.isEmpty) return;

    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => SupportScreen(
          initialType: SupportType.gameRequest,
          initialSubject: 'Incluir jogo: $title',
          initialMessage:
              'Gostaria de solicitar a inclusão do jogo $title no catálogo do DetoNOTE.',
        ),
      ),
    );
  }

  Future<void> _addToLibrary(LibraryController library, Game game) async {
    final ScaffoldMessengerState messenger = ScaffoldMessenger.of(context);
    try {
      await library.add(game.id);
      messenger
        ..hideCurrentSnackBar()
        ..showSnackBar(
          SnackBar(content: Text('"${game.title}" adicionado à biblioteca.')),
        );
    } on ApiException catch (error) {
      messenger
        ..hideCurrentSnackBar()
        ..showSnackBar(SnackBar(content: Text(error.message)));
    }
  }

  /// Tira o jogo da biblioteca (o selo do card). Pede confirmacao porque a
  /// acao apaga tambem o status e o progresso registrados.
  Future<void> _removeFromLibrary(LibraryController library, Game game) async {
    final bool? confirmed = await showDialog<bool>(
      context: context,
      builder: (BuildContext context) => AlertDialog(
        title: const Text('Remover da biblioteca?'),
        content: Text(
          '"${game.title}" sai da sua lista, com status, progresso e anotação.',
        ),
        actions: <Widget>[
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('Cancelar'),
          ),
          FilledButton(
            style: FilledButton.styleFrom(
              backgroundColor: AppColors.danger,
              foregroundColor: AppColors.onBrand,
            ),
            onPressed: () => Navigator.of(context).pop(true),
            child: const Text('Remover'),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted) return;

    final ScaffoldMessengerState messenger = ScaffoldMessenger.of(context);
    try {
      await library.remove(game.id);
      messenger
        ..hideCurrentSnackBar()
        ..showSnackBar(
          SnackBar(content: Text('"${game.title}" removido da biblioteca.')),
        );
    } on ApiException catch (error) {
      messenger
        ..hideCurrentSnackBar()
        ..showSnackBar(SnackBar(content: Text(error.message)));
    }
  }

  @override
  Widget build(BuildContext context) {
    final CatalogController controller = _controller!;
    final LibraryController library = LibraryScope.of(context);

    return Scaffold(
      appBar: AppBar(
        leading: widget.onBack == null
            ? null
            : BackToHomeButton(onPressed: widget.onBack!),
        title: const Text('Catálogo'),
      ),
      body: SafeArea(
        child: ListenableBuilder(
          listenable: Listenable.merge(<Listenable>[controller, library]),
          builder: (BuildContext context, _) {
            return Column(
              children: <Widget>[
                _SearchField(
                  controller: _searchController,
                  onChanged: controller.onQueryChanged,
                  onClear: _clearSearch,
                ),
                _PlatformFilter(
                  platforms: controller.platforms,
                  selectedId: controller.platformId,
                  onSelected: controller.selectPlatform,
                ),
                _CatalogRefinements(
                  genres: controller.genres,
                  selectedGenre: controller.genre,
                  newReleasesOnly: controller.newReleasesOnly,
                  onGenreSelected: controller.selectGenre,
                  onNewReleasesChanged: controller.setNewReleasesOnly,
                ),
                Expanded(
                  child: _CatalogBody(
                    controller: controller,
                    library: library,
                    onAdd: (Game game) => _addToLibrary(library, game),
                    onRemove: (Game game) => _removeFromLibrary(library, game),
                    onRequestGame: _requestGame,
                  ),
                ),
              ],
            );
          },
        ),
      ),
    );
  }
}

class _SearchField extends StatelessWidget {
  const _SearchField({
    required this.controller,
    required this.onChanged,
    required this.onClear,
  });

  final TextEditingController controller;
  final ValueChanged<String> onChanged;
  final VoidCallback onClear;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(20, 8, 20, 4),
      child: ValueListenableBuilder<TextEditingValue>(
        valueListenable: controller,
        builder: (BuildContext context, TextEditingValue value, _) {
          return TextField(
            controller: controller,
            onChanged: onChanged,
            textInputAction: TextInputAction.search,
            style: TextStyle(color: AppColors.textPrimary, fontSize: 14),
            cursorColor: AppColors.brandSoft,
            decoration: InputDecoration(
              hintText: 'Buscar jogos por título',
              prefixIcon: const Icon(Icons.search, size: 20),
              suffixIcon: value.text.isEmpty
                  ? null
                  : IconButton(
                      icon: const Icon(Icons.close, size: 18),
                      onPressed: onClear,
                    ),
            ),
          );
        },
      ),
    );
  }
}

class _PlatformFilter extends StatelessWidget {
  const _PlatformFilter({
    required this.platforms,
    required this.selectedId,
    required this.onSelected,
  });

  final List<Platform> platforms;
  final int? selectedId;
  final ValueChanged<int?> onSelected;

  @override
  Widget build(BuildContext context) {
    if (platforms.isEmpty) return const SizedBox(height: 8);

    return SizedBox(
      height: 48,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 8),
        itemCount: platforms.length + 1,
        separatorBuilder: (_, _) => const SizedBox(width: 8),
        itemBuilder: (BuildContext context, int index) {
          if (index == 0) {
            return _FilterChip(
              label: 'Todas',
              selected: selectedId == null,
              onTap: () => onSelected(null),
            );
          }
          final Platform platform = platforms[index - 1];
          return _FilterChip(
            label: platform.name,
            selected: selectedId == platform.id,
            onTap: () => onSelected(platform.id),
          );
        },
      ),
    );
  }
}

class _CatalogRefinements extends StatelessWidget {
  const _CatalogRefinements({
    required this.genres,
    required this.selectedGenre,
    required this.newReleasesOnly,
    required this.onGenreSelected,
    required this.onNewReleasesChanged,
  });

  final List<String> genres;
  final String? selectedGenre;
  final bool newReleasesOnly;
  final ValueChanged<String?> onGenreSelected;
  final ValueChanged<bool> onNewReleasesChanged;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: 48,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 8),
        itemCount: genres.length + 2,
        separatorBuilder: (_, _) => const SizedBox(width: 8),
        itemBuilder: (BuildContext context, int index) {
          if (index == 0) {
            return _FilterChip(
              label: 'Todos os gêneros',
              selected: selectedGenre == null,
              onTap: () => onGenreSelected(null),
            );
          }
          if (index <= genres.length) {
            final String genre = genres[index - 1];
            return _FilterChip(
              label: genre,
              selected: selectedGenre == genre,
              onTap: () => onGenreSelected(genre),
            );
          }
          return _FilterChip(
            label: 'Lançamentos',
            selected: newReleasesOnly,
            onTap: () => onNewReleasesChanged(!newReleasesOnly),
          );
        },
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
      backgroundColor: AppColors.surface,
      selectedColor: AppColors.brand,
      side: BorderSide(color: selected ? AppColors.brand : AppColors.border),
      shape: GhShapes.small(
        border: selected ? AppColors.brand : AppColors.border,
      ),
    );
  }
}

class _CatalogBody extends StatelessWidget {
  const _CatalogBody({
    required this.controller,
    required this.library,
    required this.onAdd,
    required this.onRemove,
    required this.onRequestGame,
  });

  final CatalogController controller;
  final LibraryController library;
  final ValueChanged<Game> onAdd;
  final ValueChanged<Game> onRemove;
  final ValueChanged<String> onRequestGame;

  @override
  Widget build(BuildContext context) {
    switch (controller.status) {
      case CatalogStatus.loading:
        if (controller.games.isEmpty) {
          return const Center(child: CircularProgressIndicator());
        }
        return _GameList(
          controller: controller,
          library: library,
          onAdd: onAdd,
          onRemove: onRemove,
        );
      case CatalogStatus.error:
        return ListView(
          padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
          children: <Widget>[
            EmptyState(
              icon: Icons.cloud_off_outlined,
              title: 'Não foi possível carregar o catálogo',
              message: controller.errorMessage,
              action: FilledButton.icon(
                onPressed: controller.retry,
                icon: const Icon(Icons.refresh, size: 18),
                label: const Text('Tentar novamente'),
              ),
            ),
          ],
        );
      case CatalogStatus.loaded:
        if (controller.games.isEmpty) {
          final String query = controller.query.trim();
          final bool canRequestGame =
              query.isNotEmpty &&
              controller.platformId == null &&
              controller.genre == null &&
              !controller.newReleasesOnly;
          return ListView(
            padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
            children: <Widget>[
              EmptyState(
                icon: Icons.search_off_outlined,
                title: canRequestGame
                    ? 'Jogo não encontrado no catálogo'
                    : controller.hasFilter
                    ? 'Nenhum jogo encontrado'
                    : 'Catálogo vazio',
                message: canRequestGame
                    ? 'O jogo "$query" ainda não está cadastrado. '
                          'Deseja solicitar a inclusão?'
                    : controller.hasFilter
                    ? 'Tente outro termo ou remova os filtros.'
                    : 'Os jogos publicados no backoffice aparecem aqui.',
                action: canRequestGame
                    ? FilledButton.icon(
                        onPressed: () => onRequestGame(query),
                        icon: const Icon(Icons.add_circle_outline, size: 18),
                        label: const Text('Solicitar inclusão do jogo'),
                      )
                    : null,
              ),
            ],
          );
        }
        return _GameList(
          controller: controller,
          library: library,
          onAdd: onAdd,
          onRemove: onRemove,
        );
    }
  }
}

class _GameList extends StatelessWidget {
  const _GameList({
    required this.controller,
    required this.library,
    required this.onAdd,
    required this.onRemove,
  });

  final CatalogController controller;
  final LibraryController library;
  final ValueChanged<Game> onAdd;
  final ValueChanged<Game> onRemove;

  @override
  Widget build(BuildContext context) {
    final int count = controller.total;
    final int shown = controller.games.length;
    final bool showFooter = controller.hasMore || controller.loadingMore;

    return RefreshIndicator(
      onRefresh: controller.retry,
      child: NotificationListener<ScrollNotification>(
        onNotification: (ScrollNotification notification) {
          // Perto do fim da lista, busca a proxima pagina.
          if (notification.metrics.extentAfter < 400) {
            controller.loadMore();
          }
          return false;
        },
        child: ListView.separated(
          padding: const EdgeInsets.fromLTRB(20, 12, 20, 24),
          itemCount: shown + 1 + (showFooter ? 1 : 0),
          separatorBuilder: (_, _) => const SizedBox(height: 10),
          itemBuilder: (BuildContext context, int index) {
            if (index == 0) {
              return Padding(
                padding: const EdgeInsets.only(bottom: 2),
                child: Text(
                  count == 1 ? '1 jogo' : '$count jogos',
                  style: GhFonts.labelStyle(
                    color: AppColors.textMuted,
                    size: 10,
                  ),
                ),
              );
            }
            if (index > shown) {
              return const Padding(
                padding: EdgeInsets.symmetric(vertical: 16),
                child: Center(
                  child: SizedBox(
                    width: 22,
                    height: 22,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  ),
                ),
              );
            }
            final Game game = controller.games[index - 1];
            return GameCard(
              game: game,
              isInLibrary: library.containsGame(game.id),
              onAdd: () => onAdd(game),
              onRemove: () => onRemove(game),
              onTap: () => Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) =>
                      GameDetailScreen(game: game, library: library),
                ),
              ),
            );
          },
        ),
      ),
    );
  }
}
