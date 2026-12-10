// Modelos das notificacoes do sino, conforme `NotificationRead`/`NotificationFeed`.

/// Motivo de uma notificacao (`NotificationType` da API).
enum NotificationType {
  friendRequest('friend_request', 'Pedido de amizade'),
  friendAccepted('friend_accepted', 'Amizade aceita'),
  challengeInvite('challenge_invite', 'Convite de desafio'),
  challengeAccepted('challenge_accepted', 'Desafio aceito'),
  supportResolved('support_resolved', 'Chamado resolvido'),
  wishlistReleased('wishlist_released', 'Jogo lançado');

  const NotificationType(this.value, this.label);

  final String value;
  final String label;

  /// Caminho interno do app relacionado ao aviso (mesmos do site).
  String get target => _targets[this]!;

  static NotificationType fromValue(String value) {
    return NotificationType.values.firstWhere(
      (NotificationType type) => type.value == value,
      orElse: () => NotificationType.friendRequest,
    );
  }
}

/// Destino padrao por tipo, usado quando a API nao envia [AppNotification.url].
const Map<NotificationType, String> _targets = <NotificationType, String>{
  NotificationType.friendRequest: '/amigos',
  NotificationType.friendAccepted: '/amigos',
  NotificationType.challengeInvite: '/desafios',
  NotificationType.challengeAccepted: '/desafios',
  NotificationType.supportResolved: '/suporte',
  NotificationType.wishlistReleased: '/minha-biblioteca',
};

/// Uma notificacao exibida no sino do app.
class AppNotification {
  const AppNotification({
    required this.id,
    required this.type,
    required this.typeLabel,
    required this.title,
    required this.body,
    required this.read,
    required this.createdAt,
    this.url,
  });

  final int id;
  final NotificationType type;
  final String typeLabel;
  final String title;
  final String body;

  /// Caminho (no site) relacionado a notificacao, quando houver.
  final String? url;
  final bool read;
  final DateTime createdAt;

  /// Caminho interno do app para onde o aviso aponta ao ser tocado.
  String get target => url ?? type.target;

  factory AppNotification.fromJson(Map<String, dynamic> json) {
    final Object? createdAt = json['created_at'];
    return AppNotification(
      id: json['id'] as int,
      type: NotificationType.fromValue(json['type'] as String),
      typeLabel: json['type_label'] as String,
      title: json['title'] as String,
      body: json['body'] as String,
      url: json['url'] as String?,
      read: json['read'] as bool? ?? false,
      createdAt:
          createdAt is String ? DateTime.tryParse(createdAt) ?? DateTime.now() : DateTime.now(),
    );
  }
}

/// Lista de notificacoes + total nao lidas (badge do sino).
class NotificationFeed {
  const NotificationFeed({required this.unread, required this.items});

  final int unread;
  final List<AppNotification> items;

  static const NotificationFeed empty = NotificationFeed(
    unread: 0,
    items: <AppNotification>[],
  );

  factory NotificationFeed.fromJson(Map<String, dynamic> json) {
    final List<dynamic> raw =
        json['items'] as List<dynamic>? ?? const <dynamic>[];
    return NotificationFeed(
      unread: json['unread'] as int? ?? 0,
      items: raw
          .map(
            (dynamic item) =>
                AppNotification.fromJson(item as Map<String, dynamic>),
          )
          .toList(growable: false),
    );
  }
}
