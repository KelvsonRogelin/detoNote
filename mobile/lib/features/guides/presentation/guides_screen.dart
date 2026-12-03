import 'package:flutter/material.dart';

import '../../../core/models/guide.dart';
import '../../../core/network/api_scope.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/gh_shape.dart';
import '../../../shared/widgets/back_to_home_button.dart';
import '../../../shared/widgets/empty_state.dart';
import '../data/guides_repository.dart';
import '../state/guides_controller.dart';
import 'guide_detail_screen.dart';

/// Aba "Guias": detonados publicados pela equipe, com busca por titulo.
class GuidesScreen extends StatefulWidget {
  const GuidesScreen({super.key, this.onBack});

  /// Seta de voltar para a Home (a aba de guias fica fora da Home).
  final VoidCallback? onBack;

  @override
  State<GuidesScreen> createState() => _GuidesScreenState();
}

class _GuidesScreenState extends State<GuidesScreen> {
  final TextEditingController _searchController = TextEditingController();
  GuidesController? _controller;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    // Cria o controller na primeira vez, ja com o ApiClient compartilhado.
    _controller ??= GuidesController(GuidesRepository(ApiScope.of(context)))..load();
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

  void _open(Guide guide) {
    Navigator.of(context).push(
      MaterialPageRoute<void>(builder: (_) => GuideDetailScreen(slug: guide.slug)),
    );
  }

  @override
  Widget build(BuildContext context) {
    final GuidesController controller = _controller!;

    return Scaffold(
      appBar: AppBar(
        leading: widget.onBack == null
            ? null
            : BackToHomeButton(onPressed: widget.onBack!),
        title: const Text('Guias'),
      ),
      body: SafeArea(
        child: ListenableBuilder(
          listenable: controller,
          builder: (BuildContext context, _) {
            return Column(
              children: <Widget>[
                _SearchField(
                  controller: _searchController,
                  onChanged: controller.onQueryChanged,
                  onClear: _clearSearch,
                ),
                Expanded(
                  child: _GuidesBody(controller: controller, onOpen: _open),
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
              hintText: 'Buscar detonados por título',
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

class _GuidesBody extends StatelessWidget {
  const _GuidesBody({required this.controller, required this.onOpen});

  final GuidesController controller;
  final ValueChanged<Guide> onOpen;

  @override
  Widget build(BuildContext context) {
    switch (controller.status) {
      case GuidesStatus.loading:
        if (controller.guides.isEmpty) {
          return const Center(child: CircularProgressIndicator());
        }
        return _GuideList(controller: controller, onOpen: onOpen);
      case GuidesStatus.error:
        return ListView(
          padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
          children: <Widget>[
            EmptyState(
              icon: Icons.cloud_off_outlined,
              title: 'Não foi possível carregar os detonados',
              message: controller.errorMessage,
              action: FilledButton.icon(
                onPressed: controller.retry,
                icon: const Icon(Icons.refresh, size: 18),
                label: const Text('Tentar novamente'),
              ),
            ),
          ],
        );
      case GuidesStatus.loaded:
        if (controller.guides.isEmpty) {
          return ListView(
            padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
            children: <Widget>[
              EmptyState(
                icon: Icons.menu_book_outlined,
                title: controller.hasFilter
                    ? 'Nenhum detonado encontrado'
                    : 'Nenhum detonado publicado',
                message: controller.hasFilter
                    ? 'Tente outro termo de busca.'
                    : 'Os guias e detonados publicados pela equipe aparecerão aqui, com controle de spoilers.',
              ),
            ],
          );
        }
        return _GuideList(controller: controller, onOpen: onOpen);
    }
  }
}

class _GuideList extends StatelessWidget {
  const _GuideList({required this.controller, required this.onOpen});

  final GuidesController controller;
  final ValueChanged<Guide> onOpen;

  @override
  Widget build(BuildContext context) {
    final List<Guide> guides = controller.guides;

    return RefreshIndicator(
      onRefresh: controller.retry,
      child: ListView.separated(
        padding: const EdgeInsets.fromLTRB(20, 12, 20, 24),
        itemCount: guides.length + 1,
        separatorBuilder: (_, _) => const SizedBox(height: 10),
        itemBuilder: (BuildContext context, int index) {
          if (index == 0) {
            return Padding(
              padding: const EdgeInsets.only(bottom: 2),
              child: Text(
                guides.length == 1 ? '1 detonado' : '${guides.length} detonados',
                style: GhFonts.labelStyle(color: AppColors.textMuted, size: 10),
              ),
            );
          }
          final Guide guide = guides[index - 1];
          return _GuideCard(guide: guide, onTap: () => onOpen(guide));
        },
      ),
    );
  }
}

class _GuideCard extends StatelessWidget {
  const _GuideCard({required this.guide, required this.onTap});

  final Guide guide;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final String? summary = guide.summary;

    return Material(
      color: AppColors.surface,
      shape: GhShapes.card(border: AppColors.border),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              Wrap(
                spacing: 6,
                runSpacing: 6,
                children: <Widget>[
                  _Tag(
                    label: guide.typeLabel,
                    color: AppColors.brandSoft,
                    background: AppColors.brand,
                  ),
                  _Tag(
                    label: guide.spoilerLabel,
                    color: guide.hasSpoiler ? AppColors.warning : AppColors.textMuted,
                    background: guide.hasSpoiler ? AppColors.warning : AppColors.textMuted,
                  ),
                ],
              ),
              const SizedBox(height: 10),
              Text(
                guide.title,
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  color: AppColors.textPrimary,
                  fontSize: 15,
                  fontWeight: FontWeight.w600,
                ),
              ),
              const SizedBox(height: 4),
              Text(
                guide.gameTitle,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(color: AppColors.textMuted, fontSize: 12),
              ),
              if (summary != null && summary.isNotEmpty) ...<Widget>[
                const SizedBox(height: 8),
                Text(
                  summary,
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(color: AppColors.textMuted, fontSize: 13, height: 1.35),
                ),
              ],
              if (guide.updatedLabel.isNotEmpty) ...<Widget>[
                const SizedBox(height: 10),
                Text(
                  'Atualizado em ${guide.updatedLabel}',
                  style: TextStyle(color: AppColors.textMuted, fontSize: 11),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

/// Etiqueta compacta do card (tipo do guia / nivel de spoiler).
class _Tag extends StatelessWidget {
  const _Tag({required this.label, required this.color, required this.background});

  final String label;
  final Color color;
  final Color background;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: ShapeDecoration(
        color: background.withValues(alpha: 0.16),
        shape: GhShapes.small(border: color.withValues(alpha: 0.5)),
      ),
      child: Text(
        label.toUpperCase(),
        style: GhFonts.labelStyle(color: color, size: 9, spacing: 0.8, weight: FontWeight.w700),
      ),
    );
  }
}
