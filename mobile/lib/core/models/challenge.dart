// Modelos dos desafios e do check-in diario, conforme `ChallengeRead` e
// `CheckinRead` da API.

/// Unidade de tempo do prazo de um desafio (ex.: 4 jogos em 1 mes).
enum ChallengeUnit {
  days('days', 'dias', 'dia'),
  weeks('weeks', 'semanas', 'semana'),
  months('months', 'meses', 'mês'),
  years('years', 'anos', 'ano');

  const ChallengeUnit(this.value, this.label, this.singular);

  final String value;
  final String label;
  final String singular;

  /// Rotulo coerente com o valor: singular quando o prazo e 1.
  String labelFor(int value) => value == 1 ? singular : label;

  static ChallengeUnit fromValue(String value) {
    return ChallengeUnit.values.firstWhere(
      (ChallengeUnit unit) => unit.value == value,
      orElse: () => ChallengeUnit.days,
    );
  }
}

/// Situacao de um desafio. `failed`/`completed` sao avaliados pelo periodo.
enum ChallengeStatus {
  active('active', 'Em andamento'),
  completed('completed', 'Concluído'),
  failed('failed', 'Não cumprido'),
  cancelled('cancelled', 'Cancelado');

  const ChallengeStatus(this.value, this.label);

  final String value;
  final String label;

  static ChallengeStatus fromValue(String value) {
    return ChallengeStatus.values.firstWhere(
      (ChallengeStatus status) => status.value == value,
      orElse: () => ChallengeStatus.active,
    );
  }
}

/// Situacao de um convite para um desafio compartilhado (`ChallengeShareStatus`).
enum ChallengeShareStatus {
  pending('pending', 'Convite pendente'),
  accepted('accepted', 'Participando'),
  declined('declined', 'Recusado');

  const ChallengeShareStatus(this.value, this.label);

  final String value;
  final String label;

  static ChallengeShareStatus fromValue(String value) {
    return ChallengeShareStatus.values.firstWhere(
      (ChallengeShareStatus status) => status.value == value,
      orElse: () => ChallengeShareStatus.pending,
    );
  }
}

/// Jogo fixado em um desafio (ex.: "zerar The Last of Us").
///
/// Conta dentro da meta, mas o desafio so e concluido quando este jogo estiver
/// zerado no periodo.
class ChallengeGame {
  const ChallengeGame({
    required this.gameId,
    required this.title,
    required this.completed,
    this.coverUrl,
  });

  final int gameId;
  final String title;
  final String? coverUrl;
  final bool completed;

  factory ChallengeGame.fromJson(Map<String, dynamic> json) {
    return ChallengeGame(
      gameId: json['game_id'] as int,
      title: json['title'] as String,
      coverUrl: json['cover_url'] as String?,
      completed: json['completed'] as bool? ?? false,
    );
  }
}

/// Progresso de um participante no desafio (`ChallengeParticipantRead`).
///
/// Cada participante tem o proprio progresso sobre a mesma meta e os mesmos
/// jogos fixados. `isMe` marca a linha do proprio jogador.
class ChallengeParticipant {
  const ChallengeParticipant({
    required this.rank,
    required this.userId,
    required this.name,
    required this.isOwner,
    required this.isMe,
    required this.completedCount,
    required this.targetCount,
    required this.progressPercent,
    required this.status,
    required this.statusLabel,
  });

  final int rank;
  final int userId;
  final String name;
  final bool isOwner;
  final bool isMe;
  final int completedCount;
  final int targetCount;
  final int progressPercent;
  final ChallengeStatus status;
  final String statusLabel;

  factory ChallengeParticipant.fromJson(Map<String, dynamic> json) {
    return ChallengeParticipant(
      rank: json['rank'] as int? ?? 0,
      userId: json['user_id'] as int,
      name: json['name'] as String,
      isOwner: json['is_owner'] as bool? ?? false,
      isMe: json['is_me'] as bool? ?? false,
      completedCount: json['completed_count'] as int,
      targetCount: json['target_count'] as int,
      progressPercent: json['progress_percent'] as int,
      status: ChallengeStatus.fromValue(json['status'] as String),
      statusLabel: json['status_label'] as String,
    );
  }
}

/// Convite/participacao de um amigo, do ponto de vista do dono (`ChallengeShareRead`).
class ChallengeShare {
  const ChallengeShare({
    required this.id,
    required this.userId,
    required this.name,
    required this.status,
    required this.statusLabel,
    required this.createdAt,
    this.respondedAt,
  });

  final int id;
  final int userId;
  final String name;
  final ChallengeShareStatus status;
  final String statusLabel;
  final DateTime createdAt;
  final DateTime? respondedAt;

  bool get isPending => status == ChallengeShareStatus.pending;
  bool get isAccepted => status == ChallengeShareStatus.accepted;

  factory ChallengeShare.fromJson(Map<String, dynamic> json) {
    final Object? responded = json['responded_at'];
    return ChallengeShare(
      id: json['id'] as int,
      userId: json['user_id'] as int,
      name: json['name'] as String,
      status: ChallengeShareStatus.fromValue(json['status'] as String),
      statusLabel: json['status_label'] as String,
      createdAt: DateTime.parse(json['created_at'] as String),
      respondedAt: responded is String ? DateTime.tryParse(responded) : null,
    );
  }
}

/// Convite pendente visto pelo convidado (`ChallengeInviteRead`), para aceitar
/// ou recusar.
class ChallengeInvite {
  const ChallengeInvite({
    required this.id,
    required this.challengeId,
    required this.title,
    required this.targetCount,
    required this.startDate,
    required this.endDate,
    required this.ownerName,
    required this.createdAt,
    this.games = const <ChallengeGame>[],
  });

  final int id;
  final int challengeId;
  final String title;
  final int targetCount;
  final DateTime startDate;
  final DateTime endDate;
  final String ownerName;
  final DateTime createdAt;

  /// Jogos fixados no desafio (que o convidado tambem precisara zerar).
  final List<ChallengeGame> games;

  factory ChallengeInvite.fromJson(Map<String, dynamic> json) {
    final List<dynamic> rawGames =
        json['games'] as List<dynamic>? ?? const <dynamic>[];
    return ChallengeInvite(
      id: json['id'] as int,
      challengeId: json['challenge_id'] as int,
      title: json['title'] as String,
      targetCount: json['target_count'] as int,
      startDate: DateTime.parse(json['start_date'] as String),
      endDate: DateTime.parse(json['end_date'] as String),
      ownerName: json['owner_name'] as String,
      createdAt: DateTime.parse(json['created_at'] as String),
      games: rawGames
          .map(
            (dynamic item) =>
                ChallengeGame.fromJson(item as Map<String, dynamic>),
          )
          .toList(growable: false),
    );
  }
}

/// Um desafio com o progresso calculado pelo servidor (nunca persistido):
/// conta os jogos marcados como "Concluído" dentro do periodo.
class Challenge {
  const Challenge({
    required this.id,
    required this.title,
    required this.targetCount,
    required this.completedCount,
    required this.remainingCount,
    required this.progressPercent,
    required this.startDate,
    required this.endDate,
    required this.periodDays,
    required this.daysLeft,
    required this.status,
    required this.statusLabel,
    required this.createdAt,
    this.isOwner = true,
    this.ownerName = '',
    this.games = const <ChallengeGame>[],
    this.participants = const <ChallengeParticipant>[],
    this.shares = const <ChallengeShare>[],
  });

  final int id;
  final String title;
  final int targetCount;
  final int completedCount;
  final int remainingCount;
  final int progressPercent;
  final DateTime startDate;
  final DateTime endDate;
  final int periodDays;
  final int daysLeft;
  final ChallengeStatus status;
  final String statusLabel;
  final DateTime createdAt;

  /// `true` quando o jogador atual e o dono do desafio.
  final bool isOwner;

  /// Nome publico (username) de quem criou o desafio.
  final String ownerName;

  /// Jogos fixados no desafio (vazio quando o desafio e so por quantidade).
  final List<ChallengeGame> games;

  /// Placar dos participantes (dono primeiro). Vazio/1 item = so o jogador.
  final List<ChallengeParticipant> participants;

  /// Convites do desafio; preenchido apenas para o dono.
  final List<ChallengeShare> shares;

  bool get isActive => status == ChallengeStatus.active;

  /// `true` quando ha mais de um participante (placar faz sentido).
  bool get isShared => participants.length > 1;

  factory Challenge.fromJson(Map<String, dynamic> json) {
    final List<dynamic> rawGames =
        json['games'] as List<dynamic>? ?? const <dynamic>[];
    final List<dynamic> rawParticipants =
        json['participants'] as List<dynamic>? ?? const <dynamic>[];
    final List<dynamic> rawShares =
        json['shares'] as List<dynamic>? ?? const <dynamic>[];
    return Challenge(
      id: json['id'] as int,
      title: json['title'] as String,
      targetCount: json['target_count'] as int,
      completedCount: json['completed_count'] as int,
      remainingCount: json['remaining_count'] as int,
      progressPercent: json['progress_percent'] as int,
      startDate: DateTime.parse(json['start_date'] as String),
      endDate: DateTime.parse(json['end_date'] as String),
      periodDays: json['period_days'] as int,
      daysLeft: json['days_left'] as int,
      status: ChallengeStatus.fromValue(json['status'] as String),
      statusLabel: json['status_label'] as String,
      createdAt: DateTime.parse(json['created_at'] as String),
      isOwner: json['is_owner'] as bool? ?? true,
      ownerName: json['owner_name'] as String? ?? '',
      games: rawGames
          .map(
            (dynamic item) =>
                ChallengeGame.fromJson(item as Map<String, dynamic>),
          )
          .toList(growable: false),
      participants: rawParticipants
          .map(
            (dynamic item) =>
                ChallengeParticipant.fromJson(item as Map<String, dynamic>),
          )
          .toList(growable: false),
      shares: rawShares
          .map(
            (dynamic item) =>
                ChallengeShare.fromJson(item as Map<String, dynamic>),
          )
          .toList(growable: false),
    );
  }
}

/// Estado do habito diario ("joguei hoje").
class Checkin {
  const Checkin({
    required this.checkedToday,
    required this.streak,
    required this.totalDays,
    this.lastCheckedOn,
  });

  /// Estado inicial, antes de qualquer consulta ao servidor.
  static const Checkin empty = Checkin(
    checkedToday: false,
    streak: 0,
    totalDays: 0,
  );

  final bool checkedToday;
  final int streak;
  final int totalDays;
  final DateTime? lastCheckedOn;

  factory Checkin.fromJson(Map<String, dynamic> json) {
    final Object? last = json['last_checked_on'];
    return Checkin(
      checkedToday: json['checked_today'] as bool? ?? false,
      streak: json['streak'] as int? ?? 0,
      totalDays: json['total_days'] as int? ?? 0,
      lastCheckedOn: last is String ? DateTime.tryParse(last) : null,
    );
  }
}
