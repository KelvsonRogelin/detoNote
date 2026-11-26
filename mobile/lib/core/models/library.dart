// Modelos da biblioteca pessoal, conforme `LibraryEntryRead` da API.

import 'catalog.dart';

/// Status de um jogo na biblioteca. Os valores coincidem com o backend.
enum GameStatus {
  wantToPlay('want_to_play', 'Quero jogar'),
  backlog('backlog', 'Na fila'),
  playing('playing', 'Jogando'),
  paused('paused', 'Pausado'),
  completed('completed', 'Concluído'),
  dropped('dropped', 'Abandonado');

  const GameStatus(this.value, this.label);

  final String value;
  final String label;

  static GameStatus fromValue(String value) {
    return GameStatus.values.firstWhere(
      (GameStatus status) => status.value == value,
      orElse: () => GameStatus.wantToPlay,
    );
  }
}

/// Estagios ancorados de progresso (modelo A').
///
/// O banco continua guardando um inteiro de 0 a 100, mas a interface trabalha
/// apenas com estes cinco marcos: assim o percentual e sempre coerente entre o
/// app e o portal, e "progresso" deixa de ser um numero arbitrario.
enum ProgressStage {
  notStarted('Não iniciado', 0),
  started('Comecei', 25),
  halfway('Metade', 50),
  almost('Quase lá', 75),
  done('Zerado', 100);

  const ProgressStage(this.label, this.value);

  final String label;
  final int value;

  /// Segmentos da trilha de progresso. Sao quatro: cada estagio acende um,
  /// entao "Zerado" preenche a barra por inteiro.
  static const int segments = 4;

  /// Quantos segmentos ficam acesos neste estagio.
  int get filledSegments => index;

  /// Rotulo em caixa alta para os selos e botoes.
  String get upperLabel => label.toUpperCase();

  /// Estagio mais proximo de um valor vindo da API (dados antigos ou digitados).
  static ProgressStage fromValue(int progress) {
    ProgressStage best = ProgressStage.notStarted;
    for (final ProgressStage stage in ProgressStage.values) {
      if ((progress - stage.value).abs() < (progress - best.value).abs()) {
        best = stage;
      }
    }
    return best;
  }
}

/// Prioridade de um jogo no backlog (opcional).
enum Priority {
  low('low', 'Baixa'),
  medium('medium', 'Média'),
  high('high', 'Alta');

  const Priority(this.value, this.label);

  final String value;
  final String label;

  static Priority? fromValue(String? value) {
    if (value == null) return null;
    for (final Priority priority in Priority.values) {
      if (priority.value == value) return priority;
    }
    return null;
  }
}

/// Status exibidos nos filtros fixos da biblioteca.
const List<GameStatus> kLibraryStatusFilters = <GameStatus>[
  GameStatus.wantToPlay,
  GameStatus.backlog,
  GameStatus.playing,
  GameStatus.paused,
  GameStatus.completed,
  GameStatus.dropped,
];

/// Filtro da biblioteca: usado pelos atalhos (presets) e pelo builder.
class LibraryFilter {
  const LibraryFilter({
    this.status,
    this.priority,
    this.genre,
    this.platformId,
    this.query,
  });

  /// Sem nenhum filtro aplicado.
  static const LibraryFilter none = LibraryFilter();

  final GameStatus? status;
  final Priority? priority;
  final String? genre;
  final int? platformId;
  final String? query;

  bool get isEmpty =>
      status == null &&
      priority == null &&
      (genre == null || genre!.isEmpty) &&
      platformId == null &&
      (query == null || query!.isEmpty);
  bool get isNotEmpty => !isEmpty;

  /// Há filtro além do status (usado para sinalizar o builder ativo).
  bool get hasBuilderFields =>
      priority != null ||
      (genre != null && genre!.isNotEmpty) ||
      platformId != null ||
      (query != null && query!.isNotEmpty);

  LibraryFilter copyWith({
    GameStatus? status,
    Priority? priority,
    String? genre,
    int? platformId,
    String? query,
    bool clearStatus = false,
    bool clearPriority = false,
    bool clearGenre = false,
    bool clearPlatformId = false,
    bool clearQuery = false,
  }) {
    return LibraryFilter(
      status: clearStatus ? null : (status ?? this.status),
      priority: clearPriority ? null : (priority ?? this.priority),
      genre: clearGenre ? null : (genre ?? this.genre),
      platformId: clearPlatformId ? null : (platformId ?? this.platformId),
      query: clearQuery ? null : (query ?? this.query),
    );
  }

  /// Verifica se um item da biblioteca passa por todos os critérios.
  bool matches(LibraryEntry entry) {
    if (status != null && entry.status != status) return false;
    if (priority != null && entry.priority != priority) return false;
    if (genre != null && genre!.isNotEmpty && entry.game.genre != genre) {
      return false;
    }
    if (platformId != null && entry.platform?.id != platformId) return false;
    final String term = query?.trim().toLowerCase() ?? '';
    if (term.isNotEmpty && !entry.game.title.toLowerCase().contains(term)) {
      return false;
    }
    return true;
  }
}

/// Um jogo da biblioteca do usuario, com status, progresso e anotacoes.
class LibraryEntry {
  const LibraryEntry({
    required this.id,
    required this.game,
    required this.status,
    required this.statusLabel,
    required this.progress,
    required this.platinumAchieved,
    required this.createdAt,
    required this.updatedAt,
    this.platform,
    this.priority,
    this.priorityLabel,
    this.privateNote,
    this.startedAt,
    this.completedAt,
    this.purchased = false,
  });

  final int id;
  final Game game;
  final GameStatus status;
  final String statusLabel;
  final Platform? platform;
  final Priority? priority;
  final String? priorityLabel;
  final int progress;
  final bool platinumAchieved;

  /// Marcador "comprado": quando ativo, os links de compra ficam ocultos.
  final bool purchased;
  final String? privateNote;
  final DateTime? startedAt;
  final DateTime? completedAt;
  final DateTime createdAt;
  final DateTime updatedAt;

  factory LibraryEntry.fromJson(Map<String, dynamic> json) {
    final Object? platform = json['platform'];
    return LibraryEntry(
      id: json['id'] as int,
      game: Game.fromJson(json['game'] as Map<String, dynamic>),
      status: GameStatus.fromValue(json['status'] as String),
      statusLabel: json['status_label'] as String,
      platform: platform is Map<String, dynamic>
          ? Platform.fromJson(platform)
          : null,
      priority: Priority.fromValue(json['priority'] as String?),
      priorityLabel: json['priority_label'] as String?,
      progress: json['progress'] as int,
      platinumAchieved: json['platinum_achieved'] as bool? ?? false,
      purchased: json['purchased'] as bool? ?? false,
      privateNote: json['private_note'] as String?,
      startedAt: _parseDate(json['started_at']),
      completedAt: _parseDate(json['completed_at']),
      createdAt: DateTime.parse(json['created_at'] as String),
      updatedAt: DateTime.parse(json['updated_at'] as String),
    );
  }

  static DateTime? _parseDate(Object? value) {
    return value is String ? DateTime.tryParse(value) : null;
  }
}
