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

  /// Quantos filtros (plataformas, generos, lancamentos) estao ativos.
  int _activeFilterCount(CatalogController controller) {
    int count = controller.platformIds.length + controller.selectedGenres.length;
    if (controller.newReleasesOnly) count++;
    return count;
  }

  /// Abre as opcoes de filtro em uma folha, com tudo a vista (sem faixa rolavel).
  Future<void> _openFilters(CatalogController controller) {
    return showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: AppColors.surface,
      shape: GhShapes.card(border: AppColors.border),
      builder: (BuildContext context) => _FiltersSheet(controller: controller),
    );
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
            final int activeFilters = _activeFilterCount(controller);
            return Column(
              children: <Widget>[
                _SearchRow(
                  controller: _searchController,
                  onChanged: controller.onQueryChanged,
                  onClear: _clearSearch,
                  activeFilterCount: activeFilters,
                  onOpenFilters: () => _openFilters(controller),
                ),
                if (activeFilters > 0)
                  _ActiveFiltersBar(controller: controller),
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

class _SearchRow extends StatelessWidget {
  const _SearchRow({
    required this.controller,
    required this.onChanged,
    required this.onClear,
    required this.activeFilterCount,
    required this.onOpenFilters,
  });

  final TextEditingController controller;
  final ValueChanged<String> onChanged;
  final VoidCallback onClear;
  final int activeFilterCount;
  final VoidCallback onOpenFilters;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(20, 8, 20, 4),
      child: Row(
        children: <Widget>[
          Expanded(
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
          ),
          const SizedBox(width: 8),
          _FilterButton(count: activeFilterCount, onPressed: onOpenFilters),
        ],
      ),
    );
  }
}

/// Botao "Filtros" com a contagem de opcoes selecionadas a vista.
class _FilterButton extends StatelessWidget {
  const _FilterButton({required this.count, required this.onPressed});

  final int count;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    final bool active = count > 0;
    final Color foreground = active ? AppColors.onBrand : AppColors.textPrimary;
    final Color border = active ? AppColors.brand : AppColors.border;

    return OutlinedButton(
      onPressed: onPressed,
      style: OutlinedButton.styleFrom(
        backgroundColor: active ? AppColors.brand : AppColors.surface,
        foregroundColor: foreground,
        side: BorderSide(color: border),
        shape: GhShapes.small(border: border),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: <Widget>[
          Icon(Icons.tune, size: 18, color: foreground),
          const SizedBox(width: 6),
          Text(
            'Filtros',
            style: GhFonts.labelStyle(color: foreground, size: 11, spacing: 0.6),
          ),
          if (active) ...<Widget>[
            const SizedBox(width: 6),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 1),
              decoration: BoxDecoration(
                color: AppColors.surface,
                borderRadius: BorderRadius.circular(2),
              ),
              child: Text(
                '$count',
                style: GhFonts.labelStyle(
                  color: AppColors.brandDeep,
                  size: 10,
                  weight: FontWeight.w700,
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }
}

/// Filtros selecionados visiveis abaixo da busca, removiveis com um toque.
class _ActiveFiltersBar extends StatelessWidget {
  const _ActiveFiltersBar({required this.controller});

  final CatalogController controller;

  @override
  Widget build(BuildContext context) {
    final List<Widget> chips = <Widget>[];

    for (final int platformId in controller.platformIds) {
      String label = 'Plataforma';
      for (final Platform platform in controller.platforms) {
        if (platform.id == platformId) {
          label = platform.name;
          break;
        }
      }
      chips.add(
        _ActiveFilterChip(
          label: label,
          onDeleted: () => controller.togglePlatform(platformId),
        ),
      );
    }

    for (final String genre in controller.selectedGenres) {
      chips.add(
        _ActiveFilterChip(
          label: genreLabel(genre),
          onDeleted: () => controller.toggleGenre(genre),
        ),
      );
    }

    if (controller.newReleasesOnly) {
      chips.add(
        _ActiveFilterChip(
          label: 'Lançamentos',
          onDeleted: () => controller.setNewReleasesOnly(false),
        ),
      );
    }

    if (chips.isEmpty) return const SizedBox.shrink();

    return Padding(
      padding: const EdgeInsets.fromLTRB(20, 2, 12, 2),
      child: Row(
        children: <Widget>[
          Expanded(
            child: Wrap(spacing: 8, runSpacing: 6, children: chips),
          ),
          TextButton(
            onPressed: controller.clearFilters,
            style: TextButton.styleFrom(foregroundColor: AppColors.textMuted),
            child: const Text('Limpar'),
          ),
        ],
      ),
    );
  }
}

class _ActiveFilterChip extends StatelessWidget {
  const _ActiveFilterChip({required this.label, required this.onDeleted});

  final String label;
  final VoidCallback onDeleted;

  @override
  Widget build(BuildContext context) {
    return Chip(
      label: Text(label),
      onDeleted: onDeleted,
      deleteIcon: const Icon(Icons.close, size: 14),
      deleteIconColor: AppColors.brandSoft,
      labelStyle: GhFonts.labelStyle(
        color: AppColors.textPrimary,
        size: 11,
        spacing: 0.4,
      ),
      backgroundColor: AppColors.surface,
      side: BorderSide(color: AppColors.border),
      shape: GhShapes.small(border: AppColors.border),
      visualDensity: VisualDensity.compact,
    );
  }
}

/// Folha de filtros: todas as plataformas e generos a vista, sem faixa rolavel.
class _FiltersSheet extends StatelessWidget {
  const _FiltersSheet({required this.controller});

  final CatalogController controller;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: controller,
      builder: (BuildContext context, _) {
        return SafeArea(
          top: false,
          child: ConstrainedBox(
            constraints: BoxConstraints(
              maxHeight: MediaQuery.of(context).size.height * 0.75,
            ),
            child: Padding(
              padding: const EdgeInsets.fromLTRB(20, 12, 20, 16),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Row(
                    children: <Widget>[
                      Text(
                        'Filtros',
                        style: GhFonts.labelStyle(
                          color: AppColors.textPrimary,
                          size: 13,
                          spacing: 1.2,
                        ),
                      ),
                      const Spacer(),
                      TextButton(
                        onPressed:
                            controller.hasFilter ? controller.clearFilters : null,
                        style: TextButton.styleFrom(
                          foregroundColor: AppColors.brandSoft,
                        ),
                        child: const Text('Limpar'),
                      ),
                    ],
                  ),
                  Flexible(
                    child: SingleChildScrollView(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: <Widget>[
                          const _SheetLabel('Plataformas'),
                          const SizedBox(height: 8),
                          Wrap(
                            spacing: 8,
                            runSpacing: 8,
                            children: <Widget>[
                              _FilterChip(
                                label: 'Todas',
                                selected: controller.platformIds.isEmpty,
                                onTap: controller.clearPlatforms,
                              ),
                              for (final Platform platform in controller.platforms)
                                _FilterChip(
                                  label: platform.name,
                                  selected:
                                      controller.platformIds.contains(platform.id),
                                  onTap: () => controller.togglePlatform(platform.id),
                                ),
                            ],
                          ),
                          const SizedBox(height: 16),
                          const _SheetLabel('Gêneros'),
                          const SizedBox(height: 8),
                          Wrap(
                            spacing: 8,
                            runSpacing: 8,
                            children: <Widget>[
                              _FilterChip(
                                label: 'Todos',
                                selected: controller.selectedGenres.isEmpty,
                                onTap: controller.clearGenres,
                              ),
                              for (final String genre in controller.genres)
                                _FilterChip(
                                  label: genreLabel(genre),
                                  selected:
                                      controller.selectedGenres.contains(genre),
                                  onTap: () => controller.toggleGenre(genre),
                                ),
                            ],
                          ),
                          const SizedBox(height: 16),
                          const _SheetLabel('Ordenar por'),
                          const SizedBox(height: 8),
                          Wrap(
                            spacing: 8,
                            runSpacing: 8,
                            children: <Widget>[
                              _FilterChip(
                                label: 'Título A–Z',
                                selected: controller.sort != 'desc',
                                onTap: () => controller.selectSort('asc'),
                              ),
                              _FilterChip(
                                label: 'Título Z–A',
                                selected: controller.sort == 'desc',
                                onTap: () => controller.selectSort('desc'),
                              ),
                            ],
                          ),
                          const SizedBox(height: 16),
                          const _SheetLabel('Outros'),
                          const SizedBox(height: 8),
                          Wrap(
                            spacing: 8,
                            runSpacing: 8,
                            children: <Widget>[
                              _FilterChip(
                                label: 'Lançamentos',
                                selected: controller.newReleasesOnly,
                                onTap: () => controller.setNewReleasesOnly(
                                  !controller.newReleasesOnly,
                                ),
                              ),
                            ],
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(height: 16),
                  SizedBox(
                    width: double.infinity,
                    child: FilledButton(
                      onPressed: () => Navigator.of(context).pop(),
                      style: FilledButton.styleFrom(
                        backgroundColor: AppColors.brand,
                        foregroundColor: AppColors.onBrand,
                        shape: GhShapes.small(border: AppColors.brand),
                        padding: const EdgeInsets.symmetric(vertical: 14),
                      ),
                      child: const Text('Ver resultados'),
                    ),
                  ),
                ],
              ),
            ),
          ),
        );
      },
    );
  }
}

class _SheetLabel extends StatelessWidget {
  const _SheetLabel(this.text);

  final String text;

  @override
  Widget build(BuildContext context) {
    return Text(
      text.toUpperCase(),
      style: GhFonts.labelStyle(
        color: AppColors.textMuted,
        size: 10,
        spacing: 1.2,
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
              controller.platformIds.isEmpty &&
              controller.selectedGenres.isEmpty &&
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
