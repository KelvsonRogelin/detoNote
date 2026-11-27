/// Usuario autenticado, conforme `UserRead` da API.
class AppUser {
  const AppUser({
    required this.id,
    required this.name,
    required this.email,
    this.avatarUrl,
    this.onboardingSeenAt,
    this.createdAt,
  });

  final int id;
  final String name;
  final String email;
  final String? avatarUrl;

  /// Quando o tutorial foi concluido. `null` indica um usuario novo, que
  /// ainda deve ver o onboarding no primeiro acesso.
  final DateTime? onboardingSeenAt;
  final DateTime? createdAt;

  /// `true` enquanto o jogador nao concluiu o onboarding.
  bool get needsOnboarding => onboardingSeenAt == null;

  factory AppUser.fromJson(Map<String, dynamic> json) {
    final Object? createdAt = json['created_at'];
    final Object? onboarding = json['onboarding_seen_at'];
    return AppUser(
      id: json['id'] as int,
      name: json['name'] as String,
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
