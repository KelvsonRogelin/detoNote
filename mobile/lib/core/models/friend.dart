// Modelos de amizade, conforme `FriendRead`/`FriendRequestRead` da API.

/// Situacao de um pedido de amizade (`FriendshipStatus` da API).
enum FriendshipStatus {
  pending('pending', 'Pendente'),
  accepted('accepted', 'Aceito'),
  rejected('rejected', 'Recusado');

  const FriendshipStatus(this.value, this.label);

  final String value;
  final String label;

  static FriendshipStatus fromValue(String value) {
    return FriendshipStatus.values.firstWhere(
      (FriendshipStatus status) => status.value == value,
      orElse: () => FriendshipStatus.pending,
    );
  }
}

/// Direcao de um pedido, do ponto de vista de quem consulta.
enum FriendRequestDirection {
  incoming('incoming'),
  outgoing('outgoing');

  const FriendRequestDirection(this.value);

  final String value;

  static FriendRequestDirection fromValue(String value) {
    return FriendRequestDirection.values.firstWhere(
      (FriendRequestDirection direction) => direction.value == value,
      orElse: () => FriendRequestDirection.outgoing,
    );
  }
}

/// Resumo de um jogador exibido na lista de amigos.
class Friend {
  const Friend({
    required this.id,
    required this.name,
    required this.email,
    this.username,
    this.avatarUrl,
  });

  final int id;
  final String name;

  /// Identificador publico usado para adicionar/pesquisar o jogador. `null`
  /// apenas para contas antigas que ainda nao escolheram o username.
  final String? username;
  final String email;
  final String? avatarUrl;

  /// Nome publico exibido: o username quando existir, senao o nome (contas
  /// antigas). O e-mail e pessoal e nunca e exibido.
  String get displayName =>
      (username == null || username!.isEmpty) ? name : username!;

  factory Friend.fromJson(Map<String, dynamic> json) {
    return Friend(
      id: json['id'] as int,
      name: json['name'] as String,
      username: json['username'] as String?,
      email: json['email'] as String,
      avatarUrl: json['avatar_url'] as String?,
    );
  }

  /// Iniciais usadas no avatar quando nao ha imagem.
  String get initials {
    final List<String> parts = displayName
        .trim()
        .split(RegExp(r'\s+'))
        .where((String part) => part.isNotEmpty)
        .toList();
    if (parts.isEmpty) return '?';
    if (parts.length == 1) return parts.first.substring(0, 1).toUpperCase();
    return (parts.first.substring(0, 1) + parts.last.substring(0, 1))
        .toUpperCase();
  }
}

/// Pedido de amizade, visto por uma das pontas.
class FriendRequest {
  const FriendRequest({
    required this.id,
    required this.status,
    required this.statusLabel,
    required this.direction,
    required this.createdAt,
    required this.user,
  });

  final int id;
  final FriendshipStatus status;
  final String statusLabel;
  final FriendRequestDirection direction;
  final DateTime createdAt;

  /// A outra ponta do pedido (quem enviou, quando recebido; quem recebeu,
  /// quando enviado).
  final Friend user;

  bool get isIncoming => direction == FriendRequestDirection.incoming;

  factory FriendRequest.fromJson(Map<String, dynamic> json) {
    final Object? createdAt = json['created_at'];
    return FriendRequest(
      id: json['id'] as int,
      status: FriendshipStatus.fromValue(json['status'] as String),
      statusLabel: json['status_label'] as String,
      direction: FriendRequestDirection.fromValue(json['direction'] as String),
      createdAt:
          createdAt is String ? DateTime.parse(createdAt) : DateTime.now(),
      user: Friend.fromJson(json['user'] as Map<String, dynamic>),
    );
  }
}
