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

  bool get isActive => status == ChallengeStatus.active;

  factory Challenge.fromJson(Map<String, dynamic> json) {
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
