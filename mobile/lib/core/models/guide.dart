// Modelos dos detonados, conforme `GuideSummaryRead`/`GuideRead` da API.

/// Etapa/secao de um detonado, na ordem de leitura (`position`).
class GuideSection {
  const GuideSection({
    required this.id,
    required this.title,
    required this.position,
    required this.content,
  });

  final int id;
  final String title;
  final int position;
  final String content;

  factory GuideSection.fromJson(Map<String, dynamic> json) {
    return GuideSection(
      id: json['id'] as int,
      title: json['title'] as String,
      position: json['position'] as int,
      content: json['content'] as String,
    );
  }
}

/// Detonado publicado.
///
/// A listagem (`GET /guides`) traz apenas os metadados, com [sections] vazio;
/// o detalhe (`GET /guides/{slug}`) traz as secoes preenchidas.
class Guide {
  const Guide({
    required this.id,
    required this.title,
    required this.slug,
    required this.typeLabel,
    required this.spoilerLevel,
    required this.spoilerLabel,
    required this.gameId,
    required this.gameTitle,
    required this.gameSlug,
    this.summary,
    this.updatedAt,
    this.sections = const <GuideSection>[],
  });

  final int id;
  final String title;
  final String slug;

  /// Rotulo em portugues do tipo (ex.: "Detonado completo").
  final String typeLabel;

  /// Valor cru do nivel de spoiler: `none`, `light` ou `full`.
  final String spoilerLevel;

  /// Rotulo em portugues do nivel de spoiler (ex.: "Spoilers leves").
  final String spoilerLabel;

  final int gameId;
  final String gameTitle;
  final String gameSlug;
  final String? summary;
  final DateTime? updatedAt;
  final List<GuideSection> sections;

  /// Um guia com spoilers tem o conteudo escondido ate o jogador abrir.
  bool get hasSpoiler => spoilerLevel != 'none';

  /// Ultima atualizacao no formato `dd/MM/yyyy` (vazio quando ausente).
  String get updatedLabel {
    final DateTime? date = updatedAt;
    if (date == null) return '';
    final DateTime local = date.toLocal();
    final String day = local.day.toString().padLeft(2, '0');
    final String month = local.month.toString().padLeft(2, '0');
    return '$day/$month/${local.year}';
  }

  factory Guide.fromJson(Map<String, dynamic> json) {
    final Object? updatedAt = json['updated_at'];
    final List<dynamic> rawSections = json['sections'] as List<dynamic>? ?? const <dynamic>[];
    return Guide(
      id: json['id'] as int,
      title: json['title'] as String,
      slug: json['slug'] as String,
      typeLabel: json['type_label'] as String? ?? '',
      spoilerLevel: json['spoiler_level'] as String? ?? 'none',
      spoilerLabel: json['spoiler_label'] as String? ?? '',
      gameId: json['game_id'] as int,
      gameTitle: json['game_title'] as String,
      gameSlug: json['game_slug'] as String,
      summary: json['summary'] as String?,
      updatedAt: updatedAt is String ? DateTime.tryParse(updatedAt) : null,
      sections: rawSections
          .map((dynamic item) => GuideSection.fromJson(item as Map<String, dynamic>))
          .toList(growable: false),
    );
  }
}
