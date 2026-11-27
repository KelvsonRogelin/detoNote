/// Tipos de solicitacao de suporte (`SupportRequestType` da API).
enum SupportType {
  bug('bug', 'Relatar bug'),
  gameRequest('game_request', 'Inclusão de jogo'),
  question('question', 'Dúvidas ou sugestões');

  const SupportType(this.value, this.label);

  final String value;
  final String label;

  static SupportType fromValue(String value) {
    return SupportType.values.firstWhere(
      (SupportType type) => type.value == value,
      orElse: () => SupportType.bug,
    );
  }
}

/// Status de triagem do chamado (`SupportRequestStatus` da API).
enum SupportStatus {
  open('open', 'Aberto'),
  inReview('in_review', 'Em análise'),
  inProgress('in_progress', 'Em andamento'),
  resolved('resolved', 'Resolvido'),
  closed('closed', 'Fechado');

  const SupportStatus(this.value, this.label);

  final String value;
  final String label;

  static SupportStatus fromValue(String value) {
    return SupportStatus.values.firstWhere(
      (SupportStatus status) => status.value == value,
      orElse: () => SupportStatus.open,
    );
  }
}

/// Chamado de suporte conforme `SupportRequestRead` da API.
class SupportTicket {
  const SupportTicket({
    required this.id,
    required this.type,
    required this.subject,
    required this.message,
    required this.status,
    this.attachmentUrl,
    this.adminNote,
    this.createdAt,
  });

  final int id;
  final SupportType type;
  final String subject;
  final String message;
  final SupportStatus status;

  /// Caminho da imagem anexada ao chamado (relativo ao servidor da API).
  final String? attachmentUrl;
  final String? adminNote;
  final DateTime? createdAt;

  factory SupportTicket.fromJson(Map<String, dynamic> json) {
    final Object? createdAt = json['created_at'];
    return SupportTicket(
      id: json['id'] as int,
      type: SupportType.fromValue(json['type'] as String),
      subject: json['subject'] as String,
      message: json['message'] as String,
      status: SupportStatus.fromValue(json['status'] as String),
      attachmentUrl: json['attachment_url'] as String?,
      adminNote: json['admin_note'] as String?,
      createdAt: createdAt is String ? DateTime.tryParse(createdAt) : null,
    );
  }

  /// Data de envio no formato dd/mm/aaaa hh:mm (vazio quando indisponivel).
  String get createdLabel {
    final DateTime? value = createdAt?.toLocal();
    if (value == null) return '';
    String two(int number) => number.toString().padLeft(2, '0');
    return '${two(value.day)}/${two(value.month)}/${value.year} '
        '${two(value.hour)}:${two(value.minute)}';
  }
}
