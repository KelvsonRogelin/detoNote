import 'package:flutter/material.dart';
import 'package:flutter_markdown_plus/flutter_markdown_plus.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../core/models/guide.dart';
import '../../../core/network/api_exception.dart';
import '../../../core/network/api_scope.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/gh_shape.dart';
import '../../../shared/widgets/empty_state.dart';
import '../data/guides_repository.dart';

/// Leitura de um detonado: cabecalho, resumo e secoes na ordem de publicacao.
///
/// Quando o guia declara spoilers, o conteudo fica escondido ate o jogador
/// decidir abrir (mesma regra da pagina publica no portal).
class GuideDetailScreen extends StatefulWidget {
  const GuideDetailScreen({super.key, required this.slug});

  final String slug;

  @override
  State<GuideDetailScreen> createState() => _GuideDetailScreenState();
}

class _GuideDetailScreenState extends State<GuideDetailScreen> {
  GuidesRepository? _repository;
  Guide? _guide;
  String? _error;
  bool _loading = true;
  bool _revealed = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_repository != null) return;
    _repository = GuidesRepository(ApiScope.of(context));
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final Guide guide = await _repository!.getGuide(widget.slug);
      if (!mounted) return;
      setState(() {
        _guide = guide;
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
    final Guide? guide = _guide;

    return Scaffold(
      appBar: AppBar(title: Text(guide?.title ?? 'Detonado')),
      body: SafeArea(child: _body(guide)),
    );
  }

  Widget _body(Guide? guide) {
    if (_loading) {
      return const Center(child: CircularProgressIndicator());
    }

    if (_error != null) {
      return ListView(
        padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
        children: <Widget>[
          EmptyState(
            icon: Icons.cloud_off_outlined,
            title: 'Não foi possível abrir o detonado',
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

    if (guide == null) return const SizedBox.shrink();

    final bool hidden = guide.hasSpoiler && !_revealed;

    return ListView(
      padding: const EdgeInsets.fromLTRB(20, 12, 20, 32),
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
        const SizedBox(height: 14),
        Text(
          guide.title,
          style: TextStyle(
            color: AppColors.textPrimary,
            fontSize: 24,
            fontWeight: FontWeight.w700,
            height: 1.2,
          ),
        ),
        const SizedBox(height: 6),
        Row(
          children: <Widget>[
            Icon(Icons.videogame_asset_outlined, size: 15, color: AppColors.textMuted),
            const SizedBox(width: 6),
            Expanded(
              child: Text(
                guide.gameTitle,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(color: AppColors.textMuted, fontSize: 13),
              ),
            ),
          ],
        ),
        if (guide.summary != null && guide.summary!.isNotEmpty) ...<Widget>[
          const SizedBox(height: 14),
          Text(
            guide.summary!,
            style: TextStyle(color: AppColors.textMuted, fontSize: 14, height: 1.45),
          ),
        ],
        const SizedBox(height: 20),
        if (guide.sections.isEmpty)
          EmptyState(
            icon: Icons.menu_book_outlined,
            title: 'Este detonado ainda não tem seções',
            message: 'O conteúdo será publicado pela equipe em breve.',
          )
        else if (hidden)
          _SpoilerGate(
            label: guide.spoilerLabel,
            sectionCount: guide.sections.length,
            onReveal: () => setState(() => _revealed = true),
          )
        else
          ...guide.sections.map((GuideSection section) => _SectionTile(section: section)),
      ],
    );
  }
}

/// Aviso que esconde as secoes enquanto o jogador nao confirma que quer ver.
class _SpoilerGate extends StatelessWidget {
  const _SpoilerGate({
    required this.label,
    required this.sectionCount,
    required this.onReveal,
  });

  final String label;
  final int sectionCount;
  final VoidCallback onReveal;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: ShapeDecoration(
        color: AppColors.warning.withValues(alpha: 0.10),
        shape: GhShapes.card(border: AppColors.warning.withValues(alpha: 0.35)),
      ),
      child: Column(
        children: <Widget>[
          Icon(Icons.warning_amber_rounded, color: AppColors.warning, size: 28),
          const SizedBox(height: 10),
          Text(
            'Este detonado contém ${label.toLowerCase()}',
            textAlign: TextAlign.center,
            style: TextStyle(
              color: AppColors.textPrimary,
              fontSize: 14,
              fontWeight: FontWeight.w600,
            ),
          ),
          const SizedBox(height: 6),
          Text(
            sectionCount == 1
                ? '1 seção está escondida para não estragar sua surpresa.'
                : '$sectionCount seções estão escondidas para não estragar sua surpresa.',
            textAlign: TextAlign.center,
            style: TextStyle(color: AppColors.textMuted, fontSize: 13, height: 1.35),
          ),
          const SizedBox(height: 16),
          FilledButton.icon(
            onPressed: onReveal,
            icon: const Icon(Icons.visibility_outlined, size: 18),
            label: const Text('Mostrar conteúdo'),
          ),
        ],
      ),
    );
  }
}

class _SectionTile extends StatelessWidget {
  const _SectionTile({required this.section});

  final GuideSection section;

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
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
              Container(
                width: 26,
                height: 26,
                alignment: Alignment.center,
                decoration: ShapeDecoration(
                  color: AppColors.brand.withValues(alpha: 0.16),
                  shape: GhShapes.small(border: AppColors.brand.withValues(alpha: 0.5)),
                ),
                child: Text(
                  '${section.position}',
                  style: GhFonts.labelStyle(
                    color: AppColors.brandSoft,
                    size: 11,
                    weight: FontWeight.w700,
                  ),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Padding(
                  padding: const EdgeInsets.only(top: 3),
                  child: Text(
                    section.title,
                    style: TextStyle(
                      color: AppColors.textPrimary,
                      fontSize: 15,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          _GuideMarkdown(data: section.content),
        ],
      ),
    );
  }
}

/// Renderiza o conteudo da secao (Markdown escrito no backoffice) com a
/// tipografia do app. Links abrem no navegador.
class _GuideMarkdown extends StatelessWidget {
  const _GuideMarkdown({required this.data});

  final String data;

  Future<void> _openLink(BuildContext context, String? href) async {
    final ScaffoldMessengerState messenger = ScaffoldMessenger.of(context);
    final Uri? uri = href == null ? null : Uri.tryParse(href);
    if (uri == null || !uri.hasScheme) {
      messenger
        ..hideCurrentSnackBar()
        ..showSnackBar(const SnackBar(content: Text('Link indisponível.')));
      return;
    }
    final bool launched = await launchUrl(uri, mode: LaunchMode.externalApplication);
    if (!launched) {
      messenger
        ..hideCurrentSnackBar()
        ..showSnackBar(const SnackBar(content: Text('Não foi possível abrir o link.')));
    }
  }

  @override
  Widget build(BuildContext context) {
    return MarkdownBody(
      data: data,
      selectable: true,
      onTapLink: (String text, String? href, String title) => _openLink(context, href),
      styleSheet: MarkdownStyleSheet(
        p: TextStyle(color: AppColors.textMuted, fontSize: 14, height: 1.5),
        strong: TextStyle(color: AppColors.textPrimary, fontWeight: FontWeight.w700),
        em: const TextStyle(fontStyle: FontStyle.italic),
        a: TextStyle(color: AppColors.brandSoft, decoration: TextDecoration.underline),
        h1: TextStyle(
          color: AppColors.textPrimary,
          fontSize: 18,
          fontWeight: FontWeight.w700,
          height: 1.3,
        ),
        h2: TextStyle(
          color: AppColors.textPrimary,
          fontSize: 16.5,
          fontWeight: FontWeight.w700,
          height: 1.3,
        ),
        h3: TextStyle(
          color: AppColors.textPrimary,
          fontSize: 15,
          fontWeight: FontWeight.w600,
          height: 1.3,
        ),
        h4: TextStyle(
          color: AppColors.textPrimary,
          fontSize: 14,
          fontWeight: FontWeight.w600,
        ),
        h5: TextStyle(
          color: AppColors.textPrimary,
          fontSize: 13.5,
          fontWeight: FontWeight.w600,
        ),
        h6: TextStyle(
          color: AppColors.textMuted,
          fontSize: 13,
          fontWeight: FontWeight.w600,
        ),
        listBullet: TextStyle(color: AppColors.textMuted, fontSize: 14),
        listIndent: 18,
        blockSpacing: 8,
        code: TextStyle(
          fontFamily: GhFonts.label,
          fontSize: 12.5,
          color: AppColors.brandSoft,
          backgroundColor: AppColors.surfaceHigh,
        ),
        codeblockPadding: const EdgeInsets.all(12),
        codeblockDecoration: BoxDecoration(
          color: AppColors.surfaceHigh,
          border: Border.all(color: AppColors.border),
        ),
        blockquote: TextStyle(color: AppColors.textMuted, fontStyle: FontStyle.italic),
        blockquotePadding: const EdgeInsets.fromLTRB(12, 8, 8, 8),
        blockquoteDecoration: BoxDecoration(
          color: AppColors.brand.withValues(alpha: 0.06),
          border: Border(left: BorderSide(color: AppColors.brand, width: 3)),
        ),
        horizontalRuleDecoration: BoxDecoration(
          border: Border(top: BorderSide(color: AppColors.border)),
        ),
        tableHead: TextStyle(
          color: AppColors.textPrimary,
          fontSize: 13,
          fontWeight: FontWeight.w600,
        ),
        tableBody: TextStyle(color: AppColors.textMuted, fontSize: 13),
        tableBorder: TableBorder.all(color: AppColors.border),
        tableCellsPadding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
      ),
    );
  }
}

/// Etiqueta compacta do cabecalho (tipo do guia / nivel de spoiler).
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
