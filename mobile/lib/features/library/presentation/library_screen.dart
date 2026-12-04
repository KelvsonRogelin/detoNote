import 'package:flutter/material.dart';

import '../../../core/config/app_config.dart';
import '../../../core/models/catalog.dart';
import '../../../core/models/library.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/gh_shape.dart';
import '../../../shared/widgets/back_to_home_button.dart';
import '../../../shared/widgets/empty_state.dart';
import '../../../shared/widgets/progress_milestone.dart';
import '../state/library_controller.dart';
import '../state/library_scope.dart';
import 'library_entry_sheet.dart';

/// Aba "Minha Biblioteca": jogos do usuario, status e progresso. Fase 3.
class LibraryScreen extends StatelessWidget {
  const LibraryScreen({super.key, this.onBack});

  /// Seta de voltar para a Home (a aba da biblioteca fica fora da Home).
  final VoidCallback? onBack;

  @override
  Widget build(BuildContext context) {
    final LibraryController controller = LibraryScope.of(context);

    return Scaffold(
      appBar: AppBar(
        leading: onBack == null ? null : BackToHomeButton(onPressed: onBack!),
        title: const Text('Minha Biblioteca'),
        actions: <Widget>[
          ListenableBuilder(
            listenable: controller,
            builder: (BuildContext context, _) => IconButton(
              tooltip: 'Filtros',
              onPressed: () => _openFilterSheet(context, controller),
              icon: Badge(
                isLabelVisible: controller.filter.hasBuilderFields,
                child: const Icon(Icons.tune),
              ),
            ),
          ),
        ],
      ),
      body: SafeArea(
        child: ListenableBuilder(
          listenable: controller,
          builder: (BuildContext context, _) {
            return Column(
              children: <Widget>[
                _StatusFilter(
                  selected: controller.statusFilter,
                  onSelected: controller.setStatusFilter,
                ),
                Padding(
                  padding: const EdgeInsets.fromLTRB(20, 0, 20, 4),
                  child: Align(
                    alignment: Alignment.centerLeft,
                    child: Text(
                      'Ordenada por prioridade (Alta → Baixa)',
                      style: GhFonts.labelStyle(
                        color: AppColors.textMuted,
                        size: 10,
                      ),
                    ),
                  ),
                ),
                Expanded(child: _LibraryBody(controller: controller)),
              ],
            );
          },
        ),
      ),
    );
  }
}

/// Abre a folha do builder de filtros (status, prioridade e genero).
Future<void> _openFilterSheet(
  BuildContext context,
  LibraryController controller,
) {
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    builder: (BuildContext context) => _FilterSheet(controller: controller),
  );
}

class _FilterSheet extends StatefulWidget {
  const _FilterSheet({required this.controller});

  final LibraryController controller;

  @override
  State<_FilterSheet> createState() => _FilterSheetState();
}

class _FilterSheetState extends State<_FilterSheet> {
  late GameStatus? _status = widget.controller.filter.status;
  late Priority? _priority = widget.controller.filter.priority;
  late String? _genre = widget.controller.filter.genre;
  late int? _platformId = widget.controller.filter.platformId;
  late final TextEditingController _query = TextEditingController(
    text: widget.controller.filter.query ?? '',
  );

  @override
  void dispose() {
    _query.dispose();
    super.dispose();
  }

  void _apply() {
    final String term = _query.text.trim();
    widget.controller.setFilter(
      LibraryFilter(
        status: _status,
        priority: _priority,
        genre: _genre,
        platformId: _platformId,
        query: term.isEmpty ? null : term,
      ),
    );
    Navigator.of(context).pop();
  }

  void _clear() {
    widget.controller.clearFilter();
    Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    final List<String> genres = widget.controller.availableGenres;
    final List<Platform> platforms = widget.controller.availablePlatforms;

    return Padding(
      padding: EdgeInsets.only(
        bottom: MediaQuery.of(context).viewInsets.bottom,
      ),
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(20, 12, 20, 24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: <Widget>[
            Center(
              child: Container(
                width: 40,
                height: 4,
                decoration: BoxDecoration(
                  color: AppColors.border,
                  borderRadius: BorderRadius.circular(2),
                ),
              ),
            ),
            const SizedBox(height: 16),
            Text(
              'Filtros',
              style: TextStyle(
                color: AppColors.textPrimary,
                fontSize: 18,
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(height: 20),
            const _FilterLabel('Status'),
            const SizedBox(height: 8),
            DropdownButtonFormField<GameStatus?>(
              initialValue: _status,
              dropdownColor: AppColors.surfaceHigh,
              icon: Icon(Icons.expand_more, color: AppColors.textMuted),
              style: TextStyle(color: AppColors.textPrimary, fontSize: 14),
              items: <DropdownMenuItem<GameStatus?>>[
                const DropdownMenuItem<GameStatus?>(
                  value: null,
                  child: Text('Todos'),
                ),
                ...GameStatus.values.map(
                  (GameStatus status) => DropdownMenuItem<GameStatus?>(
                    value: status,
                    // "Quero jogar" é a lista de desejo do jogador.
                    child: Text(
                      status == GameStatus.wantToPlay
                          ? 'Lista de desejo'
                          : status.label,
                    ),
                  ),
                ),
              ],
              onChanged: (GameStatus? value) => setState(() => _status = value),
            ),
            const SizedBox(height: 20),
            const _FilterLabel('Prioridade'),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: <Widget>[
                _FilterChip(
                  label: 'Qualquer',
                  selected: _priority == null,
                  onTap: () => setState(() => _priority = null),
                ),
                ...Priority.values.map(
                  (Priority priority) => _FilterChip(
                    label: priority.label,
                    selected: _priority == priority,
                    onTap: () => setState(() => _priority = priority),
                  ),
                ),
              ],
            ),
            if (platforms.isNotEmpty) ...<Widget>[
              const SizedBox(height: 20),
              const _FilterLabel('Plataforma'),
              const SizedBox(height: 8),
              DropdownButtonFormField<int?>(
                initialValue: _platformId,
                dropdownColor: AppColors.surfaceHigh,
                icon: Icon(Icons.expand_more, color: AppColors.textMuted),
                style: TextStyle(color: AppColors.textPrimary, fontSize: 14),
                items: <DropdownMenuItem<int?>>[
                  const DropdownMenuItem<int?>(
                    value: null,
                    child: Text('Todas'),
                  ),
                  ...platforms.map(
                    (Platform platform) => DropdownMenuItem<int?>(
                      value: platform.id,
                      child: Text(platform.name),
                    ),
                  ),
                ],
                onChanged: (int? value) => setState(() => _platformId = value),
              ),
            ],
            if (genres.isNotEmpty) ...<Widget>[
              const SizedBox(height: 20),
              const _FilterLabel('Gênero'),
              const SizedBox(height: 8),
              DropdownButtonFormField<String?>(
                initialValue: _genre,
                dropdownColor: AppColors.surfaceHigh,
                icon: Icon(Icons.expand_more, color: AppColors.textMuted),
                style: TextStyle(color: AppColors.textPrimary, fontSize: 14),
                items: <DropdownMenuItem<String?>>[
                  const DropdownMenuItem<String?>(
                    value: null,
                    child: Text('Todos'),
                  ),
                  ...genres.map(
                    (String genre) => DropdownMenuItem<String?>(
                      value: genre,
                      child: Text(genreLabel(genre)),
                    ),
                  ),
                ],
                onChanged: (String? value) => setState(() => _genre = value),
              ),
            ],
            const SizedBox(height: 20),
            const _FilterLabel('Buscar por título'),
            const SizedBox(height: 8),
            TextField(
              controller: _query,
              textInputAction: TextInputAction.search,
              style: TextStyle(color: AppColors.textPrimary, fontSize: 14),
              cursorColor: AppColors.brandSoft,
              onSubmitted: (_) => _apply(),
              decoration: const InputDecoration(
                hintText: 'Ex.: Zelda',
                prefixIcon: Icon(Icons.search, size: 20),
              ),
            ),
            const SizedBox(height: 24),
            Row(
              children: <Widget>[
                TextButton(onPressed: _clear, child: const Text('Limpar')),
                const Spacer(),
                FilledButton(onPressed: _apply, child: const Text('Aplicar')),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _FilterLabel extends StatelessWidget {
  const _FilterLabel(this.text);

  final String text;

  @override
  Widget build(BuildContext context) {
    return Text(
      text.toUpperCase(),
      style: GhFonts.labelStyle(color: AppColors.textMuted),
    );
  }
}

class _StatusFilter extends StatelessWidget {
  const _StatusFilter({required this.selected, required this.onSelected});

  final GameStatus? selected;
  final ValueChanged<GameStatus?> onSelected;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: 48,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 8),
        itemCount: kLibraryStatusFilters.length + 1,
        separatorBuilder: (_, _) => const SizedBox(width: 8),
        itemBuilder: (BuildContext context, int index) {
          if (index == 0) {
            return _FilterChip(
              label: 'Todos',
              selected: selected == null,
              onTap: () => onSelected(null),
            );
          }
          final GameStatus status = kLibraryStatusFilters[index - 1];
          return _FilterChip(
            // "Quero jogar" é a lista de desejo do jogador.
            label: status == GameStatus.wantToPlay
                ? 'Lista de desejo'
                : status.label,
            selected: selected == status,
            onTap: () => onSelected(status),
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

class _LibraryBody extends StatelessWidget {
  const _LibraryBody({required this.controller});

  final LibraryController controller;

  @override
  Widget build(BuildContext context) {
    switch (controller.status) {
      case LibraryStatus.loading:
        if (controller.entries.isEmpty) {
          return const Center(child: CircularProgressIndicator());
        }
        return _EntryList(controller: controller);
      case LibraryStatus.error:
        return ListView(
          padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
          children: <Widget>[
            EmptyState(
              icon: Icons.cloud_off_outlined,
              title: 'Não foi possível carregar sua biblioteca',
              message: controller.errorMessage,
              action: FilledButton.icon(
                onPressed: controller.refresh,
                icon: const Icon(Icons.refresh, size: 18),
                label: const Text('Tentar novamente'),
              ),
            ),
          ],
        );
      case LibraryStatus.loaded:
        if (controller.entries.isEmpty) {
          return ListView(
            padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
            children: const <Widget>[
              EmptyState(
                icon: Icons.videogame_asset_outlined,
                title: 'Sua biblioteca está vazia',
                message:
                    'Toque em "Catálogo" e adicione jogos para montar seu backlog e acompanhar seu progresso.',
              ),
            ],
          );
        }
        if (controller.visibleEntries.isEmpty) {
          return ListView(
            padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
            children: const <Widget>[
              EmptyState(
                icon: Icons.filter_alt_off_outlined,
                title: 'Nada por aqui',
                message:
                    'Nenhum jogo com esses filtros. Tente ajustar ou limpar.',
              ),
            ],
          );
        }
        return _EntryList(controller: controller);
    }
  }
}

class _EntryList extends StatelessWidget {
  const _EntryList({required this.controller});

  final LibraryController controller;

  @override
  Widget build(BuildContext context) {
    final List<LibraryEntry> entries = controller.visibleEntries;

    return RefreshIndicator(
      onRefresh: controller.refresh,
      child: ListView.separated(
        padding: const EdgeInsets.fromLTRB(20, 12, 20, 24),
        itemCount: entries.length + 1,
        separatorBuilder: (_, _) => const SizedBox(height: 10),
        itemBuilder: (BuildContext context, int index) {
          if (index == 0) {
            return Padding(
              padding: const EdgeInsets.only(bottom: 2),
              child: Text(
                entries.length == 1 ? '1 jogo' : '${entries.length} jogos',
                style: GhFonts.labelStyle(color: AppColors.textMuted, size: 10),
              ),
            );
          }
          final LibraryEntry entry = entries[index - 1];
          return _LibraryCard(
            entry: entry,
            onTap: () => showLibraryEntrySheet(context, controller, entry),
          );
        },
      ),
    );
  }
}

class _LibraryCard extends StatelessWidget {
  const _LibraryCard({required this.entry, required this.onTap});

  final LibraryEntry entry;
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
                          _Badge(
                            label: entry.platform!.name,
                            color: AppColors.accent,
                          ),
                        if (entry.priority != null)
                          _Badge(
                            label: entry.priority!.label,
                            color: AppColors.warning,
                          ),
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
              Icon(Icons.chevron_right, color: AppColors.textMuted, size: 20),
            ],
          ),
        ),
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

/// Cor associada a cada status (usada em badges e no seletor).
Color statusColor(GameStatus status) {
  switch (status) {
    case GameStatus.wantToPlay:
      return AppColors.accent;
    case GameStatus.backlog:
      return AppColors.textMuted;
    case GameStatus.playing:
      return AppColors.success;
    case GameStatus.paused:
      return AppColors.warning;
    case GameStatus.completed:
      return AppColors.brandSoft;
    case GameStatus.dropped:
      return AppColors.danger;
  }
}
