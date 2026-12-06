/// Usuario autenticado, conforme `UserRead` da API.
class AppUser {
  const AppUser({
    required this.id,
    required this.name,
    required this.email,
    this.username,
    this.avatarUrl,
    this.onboardingSeenAt,
    this.createdAt,
  });

  final int id;
  final String name;

  /// Identificador publico usado para adicionar e pesquisar amigos. `null`
  /// apenas para contas antigas, criadas antes deste campo existir.
  final String? username;
  final String email;
  final String? avatarUrl;

  /// Quando o tutorial foi concluido. `null` indica um usuario novo, que
  /// ainda deve ver o onboarding no primeiro acesso.
  final DateTime? onboardingSeenAt;
  final DateTime? createdAt;

  /// `true` enquanto o jogador nao concluiu o onboarding.
  bool get needsOnboarding => onboardingSeenAt == null;

  /// `true` quando a conta ainda nao escolheu o username (contas antigas).
  bool get needsUsername => username == null || username!.isEmpty;

  factory AppUser.fromJson(Map<String, dynamic> json) {
    final Object? createdAt = json['created_at'];
    final Object? onboarding = json['onboarding_seen_at'];
    return AppUser(
      id: json['id'] as int,
      name: json['name'] as String,
      username: json['username'] as String?,
      email: json['email'] as String,
      avatarUrl: json['avatar_url'] as String?,
      onboardingSeenAt:
          onboarding is String ? DateTime.tryParse(onboarding) : null,
      createdAt: createdAt is String ? DateTime.tryParse(createdAt) : null,
    );
  }

  /// Iniciais usadas no avatar quando nao ha imagem.
  String get initials {
    final List<String> parts =
        name.trim().split(RegExp(r'\s+')).where((String part) => part.isNotEmpty).toList();
    if (parts.isEmpty) return '?';
    if (parts.length == 1) return parts.first.substring(0, 1).toUpperCase();
    return (parts.first.substring(0, 1) + parts.last.substring(0, 1)).toUpperCase();
  }
}
